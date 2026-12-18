"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Play,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import { AgentFlowGraph } from "@/components/AgentFlowGraph";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { AgentExecution, ResearchProject, WorkflowStatus } from "@/lib/types";

export default function AgentWorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowStatus | null>(null);
  const [expandedAgent, setExpandedAgent] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchAll = useCallback(async () => {
    try {
      const [p, w] = await Promise.all([
        api.get<ResearchProject>(`/api/projects/${id}`),
        api.get<WorkflowStatus>(`/api/projects/${id}/status`),
      ]);
      setProject(p);
      setWorkflow(w);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace.");
    }
  }, [id]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  useEffect(() => {
    if (workflow?.status !== "running") return;
    const timer = setInterval(fetchAll, 2000);
    return () => clearInterval(timer);
  }, [workflow?.status, fetchAll]);

  const handleRun = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<WorkflowStatus>(`/api/projects/${id}/run`, {});
      setWorkflow(res);
      await fetchAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start workflow.");
    } finally {
      setBusy(false);
    }
  };

  const handleRetry = async (fromAgent?: string) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<WorkflowStatus>(`/api/projects/${id}/retry`, {
        from_agent: fromAgent,
      });
      setWorkflow(res);
      await fetchAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to retry workflow.");
    } finally {
      setBusy(false);
    }
  };

  const statusBadge = (st: string) => {
    if (st === "completed") return <Badge variant="success"><CheckCircle2 className="h-3 w-3" /> Completed</Badge>;
    if (st === "running") return <Badge variant="default"><RefreshCw className="h-3 w-3 animate-spin" /> Running</Badge>;
    if (st === "failed") return <Badge variant="danger"><AlertTriangle className="h-3 w-3" /> Failed</Badge>;
    if (st === "revision_requested") return <Badge variant="warning">Revision Requested</Badge>;
    return <Badge variant="neutral"><Clock className="h-3 w-3" /> Pending</Badge>;
  };

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        {/* Top Controls & Progress */}
        <Card>
          <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Multi-Agent LangGraph Orchestration</CardTitle>
              <CardDescription>
                {project?.questions?.[0]?.question_text || "Inspect live progress, shared state, and individual agent outputs."}
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="outline" size="sm" onClick={fetchAll}>
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </Button>
              {(workflow?.status === "failed" || workflow?.agents.some((a) => a.status === "failed")) && (
                <Button variant="secondary" size="sm" disabled={busy} onClick={() => handleRetry()}>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Retry Failed Task
                </Button>
              )}
              <Button size="sm" disabled={busy || workflow?.status === "running"} onClick={handleRun}>
                <Play className="h-3.5 w-3.5" />
                {workflow?.status === "running" ? "Running Workflow..." : "Run Full 7-Agent Pipeline"}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {error && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                {error}
              </div>
            )}
            {workflow?.error_message && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                <strong>Workflow Error:</strong> {workflow.error_message}
              </div>
            )}
            {workflow?.is_demo_mode && (
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
                <strong>Demonstration Mode Active:</strong> No external LLM API key was configured. Bibliographic search (Crossref/OpenAlex) and statistics (Pandas/SciPy/Statsmodels) are real, while narrative synthesis uses structured demonstration scaffolds. Add a Groq, OpenAI, or Anthropic key in <strong>AI Providers</strong> for live LLM reasoning.
              </div>
            )}

            <div className="space-y-1.5">
              <div className="flex justify-between text-xs text-slate-400">
                <span>
                  Current Stage: <strong className="text-cyan-300">{workflow?.current_agent || "Idle"}</strong>
                  {workflow && workflow.revision_count > 0 && ` · Critic Revisions: ${workflow.revision_count}`}
                </span>
                <span>{workflow?.progress ?? 0}%</span>
              </div>
              <Progress value={workflow?.progress ?? 0} />
            </div>

            {workflow?.agents && <AgentFlowGraph agents={workflow.agents} revisionCount={workflow.revision_count} />}
          </CardContent>
        </Card>

        {/* Seven Agent Cards */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {(workflow?.agents || []).map((agent: AgentExecution) => {
            const isExpanded = expandedAgent === agent.agent_key;
            return (
              <Card key={agent.id} className="flex flex-col justify-between">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-400">
                        Agent 0{agent.step_order}
                      </div>
                      <CardTitle className="mt-0.5 text-base">{agent.agent_name}</CardTitle>
                    </div>
                    {statusBadge(agent.status)}
                  </div>
                  <CardDescription className="text-xs leading-relaxed">{agent.responsibility}</CardDescription>
                </CardHeader>

                <CardContent className="space-y-3">
                  <div className="flex items-center gap-3">
                    <Progress value={agent.progress} />
                    <span className="text-xs text-slate-400 w-9 text-right">{agent.progress}%</span>
                  </div>

                  {agent.error_message && (
                    <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
                      <strong>Error:</strong> {agent.error_message}
                    </div>
                  )}

                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-3 text-xs text-slate-300">
                    <div className="mb-1 text-[10px] font-semibold uppercase text-slate-500">Latest Output</div>
                    {agent.output_summary || "Waiting to execute..."}
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={!agent.output_data}
                      onClick={() => setExpandedAgent(isExpanded ? null : agent.agent_key)}
                    >
                      {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                      {isExpanded ? "Hide Details" : "Inspect Output"}
                    </Button>

                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busy || workflow?.status === "running"}
                      onClick={() => handleRetry(agent.agent_key)}
                    >
                      <RotateCcw className="h-3 w-3" />
                      Re-run From Here
                    </Button>
                  </div>

                  {isExpanded && agent.output_data && (
                    <pre className="max-h-60 overflow-auto rounded-xl border border-slate-800 bg-[#040914] p-3 text-[11px] text-cyan-200">
                      {JSON.stringify(agent.output_data, null, 2)}
                    </pre>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>

        {/* Delegated Tasks */}
        {workflow?.tasks && workflow.tasks.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Delegated Tasks (Research Lead Plan)</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {workflow.tasks.map((t) => (
                <div key={t.id} className="rounded-xl border border-slate-800 bg-[#071021] p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white">{t.task_title}</span>
                    <Badge variant={t.status === "completed" ? "success" : "neutral"}>{t.status}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{t.description}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>
    </ProjectShell>
  );
}
