"""Scientific research report export service (PDF via ReportLab & DOCX via python-docx)."""

import io
import os
import tempfile
from typing import Any, Dict, List, Optional

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPORT_SECTIONS_ORDER = [
    ("1. Title", "title"),
    ("2. Abstract", "abstract"),
    ("3. Introduction", "introduction"),
    ("4. Research Problem", "research_problem"),
    ("5. Literature Review", "literature_review"),
    ("6. Research Gap", "research_gap"),
    ("7. Hypothesis", "hypothesis"),
    ("8. Methodology", "methodology"),
    ("9. Data Analysis", "data_analysis"),
    ("10. Experimental Results", "experimental_results"),
    ("11. Discussion", "discussion"),
    ("12. Validation", "validation"),
    ("13. Limitations", "limitations"),
    ("14. Conclusion", "conclusion"),
    ("15. References", "references"),
]


def _safe_xml_text(text: str) -> str:
    """Escape XML special chars for ReportLab Paragraph."""
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def _generate_chart_png(charts_summary: Dict[str, Any]) -> Optional[bytes]:
    """Render a clean summary scientific figure from real chart data."""
    corr_bars = charts_summary.get("correlation_bars") or []
    distributions = charts_summary.get("distributions") or []
    missingness = charts_summary.get("missingness_chart") or []
    if not (corr_bars or distributions or missingness):
        return None

    os.environ.setdefault("MPLCONFIGDIR", tempfile.gettempdir())
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    if corr_bars:
        items = corr_bars[:6]
        labels = [item["pair"][:28] for item in items]
        values = [item["r"] for item in items]
        bar_colors = ["#0284C7" if v >= 0 else "#DC2626" for v in values]
        ax.barh(labels, values, color=bar_colors)
        ax.axvline(0, color="#334155", linewidth=0.8)
        ax.set_xlim(-1.05, 1.05)
        ax.set_title("Top Variable Correlations (Pearson r)", fontsize=10, fontweight="bold", color="#0F172A")
        ax.set_xlabel("Correlation Coefficient (r)", fontsize=8)
    elif distributions:
        first_dist = distributions[0]
        bins = first_dist.get("bins") or []
        labels = [b["bin"] for b in bins]
        counts = [b["count"] for b in bins]
        ax.bar(range(len(labels)), counts, color="#0EA5E9")
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=35, ha="right", fontsize=7)
        ax.set_title(f"Distribution: {first_dist.get('column', 'Variable')}", fontsize=10, fontweight="bold", color="#0F172A")
        ax.set_ylabel("Count", fontsize=8)
    elif missingness:
        items = missingness[:8]
        labels = [m["column"] for m in items]
        pcts = [m["missing_pct"] for m in items]
        ax.bar(range(len(labels)), pcts, color="#0284C7")
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=7)
        ax.set_title("Dataset Missingness by Column (%)", fontsize=10, fontweight="bold", color="#0F172A")
        ax.set_ylabel("Missing (%)", fontsize=8)
    else:
        plt.close(fig)
        return None

    ax.tick_params(axis="both", labelsize=7.5)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def export_report_pdf(report: Dict[str, Any]) -> bytes:
    """Generate a formatted PDF scientific report using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=report.get("title", "ResearchMate AI Report"),
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RMTitle",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0A1628"),
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "RMMeta",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "RMHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#0F2A4A"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RMBody",
        parent=styles["Normal"],
        fontSize=9.8,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6,
    )
    banner_style = ParagraphStyle(
        "RMBanner",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#92400E"),
        backColor=colors.HexColor("#FEF3C7"),
        borderPadding=6,
        spaceAfter=10,
    )

    story: List[Any] = []
    story.append(Paragraph(_safe_xml_text(report.get("title", "Scientific Research Report")), title_style))
    story.append(
        Paragraph(
            f"Generated by ResearchMate AI | Validation Status: <b>{_safe_xml_text(report.get('validation_status', 'pending').upper())}</b>",
            meta_style,
        )
    )

    if report.get("is_demo_mode"):
        story.append(
            Paragraph(
                "<b>DEMONSTRATION MODE NOTICE:</b> No external LLM API key was configured when generating narrative sections. "
                "Literature metadata (Crossref/OpenAlex) and dataset statistics (Pandas/SciPy/Statsmodels) are real, while AI synthesis sections are demonstration scaffolds.",
                banner_style,
            )
        )

    sections: Dict[str, str] = report.get("sections") or {}
    for heading, key in REPORT_SECTIONS_ORDER:
        if key == "references":
            continue
        content = sections.get(key) or "No content recorded for this section."
        story.append(Paragraph(heading, h2_style))
        story.append(Paragraph(_safe_xml_text(content), body_style))

    # Embedded chart figure if available
    chart_png = _generate_chart_png(report.get("charts_summary") or {})
    if chart_png:
        story.append(Spacer(1, 6))
        story.append(Paragraph("Quantitative Data Figure", h2_style))
        story.append(RLImage(io.BytesIO(chart_png), width=5.8 * inch, height=2.9 * inch))
        story.append(Spacer(1, 8))

    # Structured tables
    for tbl in (report.get("tables_data") or [])[:4]:
        headers = tbl.get("headers") or []
        rows = tbl.get("rows") or []
        if headers and rows:
            story.append(Paragraph(_safe_xml_text(tbl.get("title", "Data Table")), h2_style))
            table_data = [[str(h) for h in headers]] + [[str(c)[:38] for c in r] for r in rows[:15]]
            rl_table = Table(table_data, repeatRows=1)
            rl_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A1628")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(rl_table)
            story.append(Spacer(1, 8))

    # 15. References
    story.append(Paragraph("15. References", h2_style))
    refs: List[Dict[str, Any]] = report.get("references") or []
    if refs:
        for idx, ref in enumerate(refs, start=1):
            authors = ", ".join(ref.get("authors") or ["Unknown Author"])
            year = ref.get("publication_year") or "n.d."
            title = ref.get("title") or "Untitled"
            doi = ref.get("doi")
            url = ref.get("source_url") or ""
            citation = f"[{idx}] {authors} ({year}). {title}."
            if doi:
                citation += f" DOI: {doi}."
            elif url:
                citation += f" URL: {url}"
            story.append(Paragraph(_safe_xml_text(citation), body_style))
    else:
        ref_text = sections.get("references") or "No external references were retrieved for this report."
        story.append(Paragraph(_safe_xml_text(ref_text), body_style))

    doc.build(story)
    buf.seek(0)
    return buf.read()


def export_report_docx(report: Dict[str, Any]) -> bytes:
    """Generate a formatted Word (.docx) scientific report using python-docx."""
    doc = Document()

    title_p = doc.add_heading(report.get("title", "Scientific Research Report"), level=0)
    for run in title_p.runs:
        run.font.color.rgb = RGBColor(10, 22, 40)

    meta = doc.add_paragraph(
        f"Generated by ResearchMate AI  |  Validation Status: {report.get('validation_status', 'pending').upper()}"
    )
    meta.runs[0].font.size = Pt(9.5)
    meta.runs[0].font.color.rgb = RGBColor(71, 85, 105)

    if report.get("is_demo_mode"):
        notice = doc.add_paragraph()
        r = notice.add_run(
            "DEMONSTRATION MODE NOTICE: No external LLM API key was configured for narrative synthesis. "
            "Literature metadata and statistical calculations remain real; AI synthesis uses structured demonstration scaffolds."
        )
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(146, 64, 14)

    sections: Dict[str, str] = report.get("sections") or {}
    for heading, key in REPORT_SECTIONS_ORDER:
        if key == "references":
            continue
        doc.add_heading(heading, level=1)
        doc.add_paragraph(str(sections.get(key) or "No content recorded for this section."))

    chart_png = _generate_chart_png(report.get("charts_summary") or {})
    if chart_png:
        doc.add_heading("Quantitative Data Figure", level=1)
        doc.add_picture(io.BytesIO(chart_png), width=Inches(5.8))

    for tbl in (report.get("tables_data") or [])[:4]:
        headers = tbl.get("headers") or []
        rows = tbl.get("rows") or []
        if headers and rows:
            doc.add_heading(str(tbl.get("title", "Data Table")), level=2)
            word_table = doc.add_table(rows=1, cols=len(headers))
            word_table.style = "Table Grid"
            hdr_cells = word_table.rows[0].cells
            for i, h in enumerate(headers):
                hdr_cells[i].text = str(h)
            for r in rows[:15]:
                row_cells = word_table.add_row().cells
                for i in range(len(headers)):
                    val = r[i] if i < len(r) else ""
                    row_cells[i].text = str(val)

    doc.add_heading("15. References", level=1)
    refs: List[Dict[str, Any]] = report.get("references") or []
    if refs:
        for idx, ref in enumerate(refs, start=1):
            authors = ", ".join(ref.get("authors") or ["Unknown Author"])
            year = ref.get("publication_year") or "n.d."
            title = ref.get("title") or "Untitled"
            doi = ref.get("doi")
            url = ref.get("source_url") or ""
            citation = f"[{idx}] {authors} ({year}). {title}."
            if doi:
                citation += f" DOI: {doi}."
            elif url:
                citation += f" URL: {url}"
            doc.add_paragraph(citation)
    else:
        doc.add_paragraph(str(sections.get("references") or "No external references were retrieved."))

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
