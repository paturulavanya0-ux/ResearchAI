"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import { AlertCircle, BookOpen, ExternalLink, Lock, Search } from "lucide-react";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { LiteraturePaper, ResearchProject } from "@/lib/types";

export default function LiteratureReviewPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [papers, setPapers] = useState<LiteraturePaper[]>([]);
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [notices, setNotices] = useState<string[]>([]);

  const loadData = useCallback(async () => {
    const [p, lits] = await Promise.all([
      api.get<ResearchProject>(`/api/projects/${id}`),
      api.get<LiteraturePaper[]>(`/api/projects/${id}/literature`),
    ]);
    setProject(p);
    setPapers(lits);
    if (!query && p.questions?.[0]?.question_text) {
      setQuery(p.questions[0].question_text.slice(0, 120));
    }
  }, [id, query]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setNotices([]);
    try {
      const res = await api.post<{ papers: unknown[]; errors: string[] }>("/api/literature/search", {
        query: query.trim(),
        limit: 8,
        save_to_project_id: id,
      });
      if (res.errors?.length) setNotices(res.errors);
      await loadData();
    } finally {
      setSearching(false);
    }
  };

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-cyan-400" />
              Literature Discovery (Crossref &amp; OpenAlex)
            </CardTitle>
            <CardDescription>
              Every paper below comes directly from live bibliographic APIs. Unavailable full-text documents are clearly flagged.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSearch} className="flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-3 h-4 w-4 text-slate-500" />
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search peer-reviewed papers by topic, mechanism, or keywords..."
                  className="pl-9"
                />
              </div>
              <Button type="submit" disabled={searching}>
                {searching ? "Searching APIs..." : "Search & Add to Project"}
              </Button>
            </form>
            {notices.map((n, i) => (
              <div key={i} className="mt-3 flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{n}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        {papers.length === 0 ? (
          <Card>
            <CardContent className="p-8 text-center text-sm text-slate-400">
              No literature papers saved yet. Run the workflow or search Crossref &amp; OpenAlex above.
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-4">
            {papers.map((paper) => (
              <Card key={paper.id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="default">{paper.source_api.toUpperCase()}</Badge>
                      {paper.publication_date && <Badge variant="neutral">{paper.publication_date}</Badge>}
                      {paper.relevance_score !== null && paper.relevance_score !== undefined && (
                        <Badge variant="success">Relevance: {Math.round(paper.relevance_score * 100)}%</Badge>
                      )}
                      {!paper.full_text_available && (
                        <Badge variant="warning">
                          <Lock className="h-3 w-3" />
                          Full Text Unavailable (Metadata/Abstract Only)
                        </Badge>
                      )}
                    </div>
                    {paper.source_url && (
                      <a
                        href={paper.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
                      >
                        View Source
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                  <CardTitle className="mt-2 text-lg leading-snug">{paper.title}</CardTitle>
                  <CardDescription className="text-xs text-slate-300">
                    {paper.authors.join(", ")}
                    {paper.journal ? ` · ${paper.journal}` : ""}
                    {paper.doi ? ` · DOI: ${paper.doi}` : ""}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  {paper.abstract ? (
                    <div className="rounded-xl border border-slate-800 bg-[#071021] p-3.5 text-xs leading-relaxed text-slate-300">
                      <div className="mb-1 text-[10px] font-semibold uppercase text-slate-500">Abstract</div>
                      {paper.abstract}
                    </div>
                  ) : (
                    <p className="text-xs italic text-slate-500">Abstract unavailable in API metadata.</p>
                  )}

                  {paper.relevance_explanation && (
                    <p className="text-xs text-cyan-300/90">
                      <strong>Relevance:</strong> {paper.relevance_explanation}
                    </p>
                  )}
                  {paper.key_findings && (
                    <p className="text-xs text-slate-300">
                      <strong>Summary:</strong> {paper.key_findings}
                    </p>
                  )}
                  {paper.research_gaps && (
                    <p className="text-xs text-amber-200/90">
                      <strong>Gap / Availability Note:</strong> {paper.research_gaps}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </ProjectShell>
  );
}
