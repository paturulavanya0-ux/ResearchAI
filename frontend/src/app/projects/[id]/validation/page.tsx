"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { ResearchProject, ValidationResult } from "@/lib/types";

export default function ValidationPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [validations, setValidations] = useState<ValidationResult[]>([]);
  const [rerunning, setRerunning] = useState(false);

  const loadData = useCallback(async () => {
    const [p, v] = await Promise.all([
      api.get<ResearchProject>(`/api/projects/${id}`),
      api.get<ValidationResult[]>(`/api/projects/${id}/validation`),
    ]);
    setProject(p);
    setValidations(v);
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRerun = async () => {
    setRerunning(true);
    try {
      const updated = await api.post<ValidationResult[]>(`/api/projects/${id}/validation/rerun`, {});
      setValidations(updated);
      await loadData();
    } finally {
      setRerunning(false);
    }
  };

  const latest = validations[0];

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        <Card>
          <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-cyan-400" />
                Critic &amp; Scientific Validation Audit
              </CardTitle>
              <CardDescription>
                Independent consistency, citation provenance, statistical assumption, and bias audit.
              </CardDescription>
            </div>
            <Button size="sm" variant="secondary" disabled={rerunning} onClick={handleRerun}>
              <RefreshCw className={`h-3.5 w-3.5 ${rerunning ? "animate-spin" : ""}`} />
              {rerunning ? "Re-validating..." : "Re-run Critic Audit"}
            </Button>
          </CardHeader>

          <CardContent>
            {!latest ? (
              <p className="text-sm text-slate-400">
                No validation results yet. Run the 7-agent workflow from the Agent Workspace.
              </p>
            ) : (
              <div className="space-y-5">
                <div className="flex flex-wrap items-center gap-3">
                  <Badge
                    variant={
                      latest.validation_status === "approved"
                        ? "success"
                        : latest.validation_status === "revision_requested"
                        ? "warning"
                        : "danger"
                    }
                  >
                    Status: {latest.validation_status.toUpperCase()}
                  </Badge>
                  <Badge variant="default">Evidence Quality: {latest.evidence_quality}</Badge>
                  <Badge variant="neutral">
                    Confidence Score: {Math.round(latest.confidence_score * 100)}%
                  </Badge>
                  {latest.human_verification_required && (
                    <Badge variant="warning">Human Expert Verification Recommended</Badge>
                  )}
                </div>

                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="text-xs font-semibold text-cyan-300">Consistency Check</div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{latest.consistency_check}</p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="text-xs font-semibold text-cyan-300">Citation Check</div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{latest.citation_check}</p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="text-xs font-semibold text-cyan-300">Statistical Check</div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{latest.statistical_check}</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-amber-300">
                      <AlertTriangle className="h-4 w-4" />
                      Identified Issues &amp; Biases
                    </div>
                    <ul className="space-y-1.5 text-xs text-slate-300">
                      {latest.identified_issues.map((item, i) => (
                        <li key={i}>&bull; {item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-emerald-300">
                      <CheckCircle2 className="h-4 w-4" />
                      Recommendations
                    </div>
                    <ul className="space-y-1.5 text-xs text-slate-300">
                      {latest.recommendations.map((item, i) => (
                        <li key={i}>&bull; {item}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                {latest.confidence_limitations.length > 0 && (
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-slate-200">
                      <ShieldAlert className="h-4 w-4 text-cyan-400" />
                      Confidence Limitations
                    </div>
                    <ul className="space-y-1 text-xs text-slate-400">
                      {latest.confidence_limitations.map((lim, i) => (
                        <li key={i}>&bull; {lim}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </ProjectShell>
  );
}
