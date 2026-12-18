"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, ExternalLink, FileText } from "lucide-react";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import type { ResearchProject, ResearchReport } from "@/lib/types";

const ORDERED_SECTIONS: Array<[string, string]> = [
  ["title", "1. Title"],
  ["abstract", "2. Abstract"],
  ["introduction", "3. Introduction"],
  ["research_problem", "4. Research Problem"],
  ["literature_review", "5. Literature Review"],
  ["research_gap", "6. Research Gap"],
  ["hypothesis", "7. Hypothesis"],
  ["methodology", "8. Methodology"],
  ["data_analysis", "9. Data Analysis"],
  ["experimental_results", "10. Experimental Results"],
  ["discussion", "11. Discussion"],
  ["validation", "12. Validation"],
  ["limitations", "13. Limitations"],
  ["conclusion", "14. Conclusion"],
  ["references", "15. References"],
];

export default function ResearchReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [report, setReport] = useState<ResearchReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const p = await api.get<ResearchProject>(`/api/projects/${id}`);
    setProject(p);
    try {
      const r = await api.get<ResearchReport>(`/api/projects/${id}/report`);
      setReport(r);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setReport(null);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load report.");
      }
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        <Card>
          <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5 text-cyan-400" />
                Structured Scientific Report
              </CardTitle>
              <CardDescription>
                15-section publication report compiled from all verified agent findings.
              </CardDescription>
            </div>

            {report && (
              <div className="flex flex-wrap items-center gap-2.5">
                <Badge
                  variant={
                    report.validation_status === "approved"
                      ? "success"
                      : report.validation_status === "revision_requested"
                      ? "warning"
                      : "danger"
                  }
                >
                  Validation: {report.validation_status.toUpperCase()}
                </Badge>
                <Button
                  size="sm"
                  onClick={() => api.downloadFile(`/api/projects/${id}/report/export/pdf`, "research_report.pdf")}
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => api.downloadFile(`/api/projects/${id}/report/export/docx`, "research_report.docx")}
                >
                  <Download className="h-3.5 w-3.5" />
                  Export DOCX
                </Button>
              </div>
            )}
          </CardHeader>

          {error && (
            <CardContent>
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                {error}
              </div>
            </CardContent>
          )}
        </Card>

        {!report ? (
          <Card>
            <CardContent className="p-8 text-center text-sm text-slate-400">
              No report generated yet. Launch the 7-agent workflow in the Agent Workspace to compile your report.
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-5">
            {report.is_demo_mode && (
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-amber-200">
                <strong>Demonstration Mode Notice:</strong> Narrative synthesis sections were produced without a live LLM API key. Bibliographic records and statistical calculations remain real.
              </div>
            )}

            {/* Embedded Data Figure */}
            {report.charts_summary?.correlation_bars && report.charts_summary.correlation_bars.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Figure 1: Key Quantitative Correlations</CardTitle>
                </CardHeader>
                <CardContent className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={report.charts_summary.correlation_bars} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" domain={[-1, 1]} stroke="#94a3b8" fontSize={11} />
                      <YAxis type="category" dataKey="pair" width={140} stroke="#94a3b8" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0b172c", borderColor: "#334155", color: "#f8fafc" }} />
                      <Bar dataKey="r" fill="#06b6d4" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            )}

            {/* Embedded Statistical Tables */}
            {report.tables_data.map((tbl, idx) => (
              <Card key={idx}>
                <CardHeader>
                  <CardTitle className="text-base">{tbl.title}</CardTitle>
                </CardHeader>
                <CardContent className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        {tbl.headers.map((h) => (
                          <th key={h} className="py-2 pr-4">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {tbl.rows.map((row, rIdx) => (
                        <tr key={rIdx}>
                          {row.map((cell, cIdx) => (
                            <td key={cIdx} className="py-2 pr-4 text-slate-200">{String(cell)}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            ))}

            {/* All 15 Report Sections */}
            <Card>
              <CardContent className="divide-y divide-slate-800/80 p-6">
                {ORDERED_SECTIONS.map(([key, label]) => (
                  <section key={key} className="py-5 first:pt-0 last:pb-0">
                    <h3 className="text-base font-bold text-cyan-300">{label}</h3>
                    <div className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-200">
                      {report.sections?.[key] || "No content available for this section."}
                    </div>
                  </section>
                ))}
              </CardContent>
            </Card>

            {/* Structured References */}
            {report.references.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Verified Reference Links</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5 text-xs">
                  {report.references.map((ref, idx) => (
                    <div key={idx} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#071021] p-3">
                      <div>
                        <span className="font-semibold text-white">[{idx + 1}] {ref.title}</span>
                        <div className="mt-0.5 text-slate-400">
                          {ref.authors.join(", ")} ({ref.publication_year || "n.d."}) {ref.doi ? `· DOI: ${ref.doi}` : ""}
                        </div>
                      </div>
                      {ref.source_url && (
                        <a
                          href={ref.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-cyan-400 hover:text-cyan-300"
                        >
                          Open <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </div>
    </ProjectShell>
  );
}
