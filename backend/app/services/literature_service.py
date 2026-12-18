"""Literature search integration for Crossref and OpenAlex scientific APIs."""

import html
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings

logger = logging.getLogger("researchmate.literature")

JATS_TAG_RE = re.compile(r"<[^>]+>")


def _clean_abstract(text: Optional[str]) -> Optional[str]:
    """Strip JATS/HTML tags and normalize whitespace in abstracts."""
    if not text:
        return None
    cleaned = JATS_TAG_RE.sub(" ", html.unescape(text))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> Optional[str]:
    """Reconstruct readable abstract text from OpenAlex abstract_inverted_index."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return None
    positions: List[Tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        if isinstance(idxs, list):
            for idx in idxs:
                positions.append((idx, word))
    if not positions:
        return None
    positions.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positions)


def _compute_relevance(query: str, title: str, abstract: Optional[str]) -> Tuple[float, str]:
    """Compute transparent lexical overlap relevance score between query and paper."""
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "using",
        "based", "study", "analysis", "effect", "effects", "what", "how", "does",
    }
    terms = [
        t for t in re.findall(r"[a-z0-9]+", query.lower())
        if len(t) >= 3 and t not in stop
    ]
    if not terms:
        return 0.5, "Matched general query metadata."
    haystack = f"{title} {abstract or ''}".lower()
    matched = [t for t in dict.fromkeys(terms) if t in haystack]
    score = round(min(0.99, 0.25 + 0.75 * (len(matched) / len(set(terms)))), 2)
    if matched:
        explanation = f"Matched key query terms: {', '.join(matched[:6])}."
    else:
        explanation = "Retrieved via semantic/metadata API index without exact keyword overlap in title/abstract."
    return score, explanation


def search_crossref(query: str, limit: int = 5) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Query Crossref Works API for real scientific metadata."""
    settings = get_settings()
    headers = {
        "User-Agent": f"ResearchMateAI/1.0 (mailto:{settings.RESEARCH_CONTACT_EMAIL})"
    }
    params = {
        "query": query,
        "rows": limit,
        "select": "DOI,title,author,published-print,published-online,created,container-title,abstract,URL,is-referenced-by-count,link",
    }
    papers: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=15.0, headers=headers) as client:
            resp = client.get("https://api.crossref.org/works", params=params)
            resp.raise_for_status()
            items = resp.json().get("message", {}).get("items", [])

        for item in items:
            titles = item.get("title") or []
            title = titles[0].strip() if titles else ""
            if not title:
                continue

            authors = []
            for a in (item.get("author") or [])[:12]:
                given = (a.get("given") or "").strip()
                family = (a.get("family") or "").strip()
                full = f"{given} {family}".strip()
                if full:
                    authors.append(full)

            pub_parts = (
                (item.get("published-print") or {}).get("date-parts")
                or (item.get("published-online") or {}).get("date-parts")
                or (item.get("created") or {}).get("date-parts")
                or []
            )
            year = None
            pub_date = None
            if pub_parts and isinstance(pub_parts[0], list) and pub_parts[0]:
                year = int(pub_parts[0][0])
                pub_date = "-".join(str(p).zfill(2) for p in pub_parts[0][:3])

            doi = item.get("DOI")
            url = item.get("URL") or (f"https://doi.org/{doi}" if doi else None)
            abstract = _clean_abstract(item.get("abstract"))
            journals = item.get("container-title") or []
            journal = journals[0] if journals else None

            links = item.get("link") or []
            has_open_pdf = any(
                "pdf" in (lnk.get("content-type") or "").lower()
                and lnk.get("intended-application") == "text-mining"
                for lnk in links
            )

            rel_score, rel_note = _compute_relevance(query, title, abstract)
            papers.append(
                {
                    "title": title,
                    "authors": authors or ["Author metadata unavailable"],
                    "publication_year": year,
                    "publication_date": pub_date,
                    "journal": journal,
                    "doi": doi,
                    "source_url": url,
                    "source_api": "crossref",
                    "abstract": abstract,
                    "relevance_score": rel_score,
                    "relevance_explanation": rel_note,
                    "full_text_available": has_open_pdf,
                    "citation_count": item.get("is-referenced-by-count"),
                }
            )
        return papers, None
    except Exception as exc:
        logger.warning("Crossref search failed: %s", exc)
        return [], f"Crossref API unavailable: {exc}"


def search_openalex(query: str, limit: int = 5) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Query OpenAlex Works API for real scientific papers and open-access status."""
    settings = get_settings()
    headers = {
        "User-Agent": f"ResearchMateAI/1.0 (mailto:{settings.RESEARCH_CONTACT_EMAIL})"
    }
    params = {
        "search": query,
        "per-page": limit,
        "mailto": settings.RESEARCH_CONTACT_EMAIL,
    }
    papers: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=15.0, headers=headers) as client:
            resp = client.get("https://api.openalex.org/works", params=params)
            resp.raise_for_status()
            results = resp.json().get("results", [])

        for item in results:
            title = (item.get("title") or "").strip()
            if not title:
                continue

            authors = []
            for authorship in (item.get("authorships") or [])[:12]:
                name = (authorship.get("author") or {}).get("display_name")
                if name:
                    authors.append(name)

            raw_doi = item.get("doi") or ""
            doi = raw_doi.replace("https://doi.org/", "").replace("http://doi.org/", "") or None
            oa = item.get("open_access") or {}
            oa_url = oa.get("oa_url")
            landing_url = ((item.get("primary_location") or {}).get("landing_page_url")) or item.get("id")
            source_url = oa_url or (f"https://doi.org/{doi}" if doi else landing_url)

            journal = ((item.get("primary_location") or {}).get("source") or {}).get("display_name")
            abstract = _reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
            year = item.get("publication_year")
            pub_date = item.get("publication_date") or (str(year) if year else None)
            full_text_available = bool(oa.get("is_oa") and oa_url)

            rel_score, rel_note = _compute_relevance(query, title, abstract)
            papers.append(
                {
                    "title": title,
                    "authors": authors or ["Author metadata unavailable"],
                    "publication_year": year,
                    "publication_date": pub_date,
                    "journal": journal,
                    "doi": doi,
                    "source_url": source_url,
                    "source_api": "openalex",
                    "abstract": abstract,
                    "relevance_score": rel_score,
                    "relevance_explanation": rel_note,
                    "full_text_available": full_text_available,
                    "citation_count": item.get("cited_by_count"),
                }
            )
        return papers, None
    except Exception as exc:
        logger.warning("OpenAlex search failed: %s", exc)
        return [], f"OpenAlex API unavailable: {exc}"


def search_scientific_literature(query: str, limit: int = 8) -> Dict[str, Any]:
    """
    Search both Crossref and OpenAlex, deduplicate by DOI/title, and return verified metadata.
    Never fabricates papers or DOIs.
    """
    per_source = max(3, (limit + 1) // 2)
    oa_papers, oa_err = search_openalex(query, limit=per_source)
    cr_papers, cr_err = search_crossref(query, limit=per_source)

    merged: List[Dict[str, Any]] = []
    seen_dois = set()
    seen_titles = set()

    # Prefer OpenAlex first (often has reconstructed abstracts + OA status), then Crossref
    for paper in oa_papers + cr_papers:
        doi_norm = (paper.get("doi") or "").strip().lower()
        title_norm = re.sub(r"\W+", "", (paper.get("title") or "").lower())
        if doi_norm and doi_norm in seen_dois:
            continue
        if title_norm and title_norm in seen_titles:
            continue
        if doi_norm:
            seen_dois.add(doi_norm)
        if title_norm:
            seen_titles.add(title_norm)
        merged.append(paper)

    merged.sort(key=lambda p: (p.get("relevance_score") or 0.0, p.get("citation_count") or 0), reverse=True)
    merged = merged[:limit]

    errors = [e for e in (oa_err, cr_err) if e]
    unavailable_full_text_count = sum(1 for p in merged if not p.get("full_text_available"))

    return {
        "papers": merged,
        "errors": errors,
        "total_retrieved": len(merged),
        "unavailable_full_text_count": unavailable_full_text_count,
    }
