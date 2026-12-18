"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Database,
  FolderKanban,
  PlusCircle,
  Settings,
  Trash2,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import type { DashboardStats } from "@/lib/types";

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [fetching, setFetching] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStats = useCallback(async () => {
    try {
      const data = await api.get<DashboardStats>("/api/dashboard/stats");
      setStats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setFetching(false);
    }
  }, []);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/auth");
      return;
    }
    if (user) {
      loadStats();
    }
  }, [loading, user, router, loadStats]);

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`Delete research project "${title}"?`)) return;
    await api.delete(`/api/projects/${id}`);
    loadStats();
  };

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#060e1f] text-slate-200">
        <Navbar />
        <div className="flex h-[65vh] items-center justify-center text-sm text-slate-400">
          Loading researcher dashboard...
        </div>
      </div>
    );
  }

  const kpis = [
    { label: "Total Research Projects", value: stats?.total_projects ?? 0, icon: FolderKanban, color: "text-cyan-400" },
    { label: "Completed Projects", value: stats?.completed_projects ?? 0, icon: CheckCircle2, color: "text-emerald-400" },
    { label: "Active Workflows", value: stats?.active_workflows ?? 0, icon: Activity, color: "text-blue-400" },
    { label: "Uploaded Datasets", value: stats?.uploaded_datasets ?? 0, icon: Database, color: "text-indigo-300" },
  ];

  return (
    <div className="min-h-screen bg-[#060e1f] text-slate-100">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white sm:text-3xl">Research Dashboard</h1>
            <p className="mt-1 text-sm text-slate-400">
              Coordinate multi-agent investigations, inspect datasets, and review generated reports.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/settings">
              <Button variant="outline">
                <Settings className="h-4 w-4" />
                Configure AI Providers
              </Button>
            </Link>
            <Link href="/research/new">
              <Button>
                <PlusCircle className="h-4 w-4" />
                Create New Research
              </Button>
            </Link>
          </div>
        </div>

        {error && (
          <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
            {error}
          </div>
        )}

        {/* KPI Grid */}
        <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpis.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <Card key={kpi.label}>
                <CardContent className="flex items-center justify-between p-6">
                  <div>
                    <p className="text-xs font-medium text-slate-400">{kpi.label}</p>
                    <p className="mt-2 text-3xl font-bold text-white">{fetching ? "—" : kpi.value}</p>
                  </div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-800/80 border border-slate-700">
                    <Icon className={`h-5 w-5 ${kpi.color}`} />
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Recent Projects */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Recent Research Projects</CardTitle>
              <CardDescription>Open any project to inspect its 7-agent workspace, data, and report.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {!fetching && (!stats?.recent_projects || stats.recent_projects.length === 0) ? (
                <div className="rounded-xl border border-dashed border-slate-700 bg-[#071021] p-8 text-center">
                  <p className="text-sm text-slate-300">No research projects yet.</p>
                  <p className="mt-1 text-xs text-slate-500">
                    Start your first scientific workflow with optional CSV/Excel dataset analysis.
                  </p>
                  <Link href="/research/new" className="mt-4 inline-block">
                    <Button size="sm">
                      <PlusCircle className="h-4 w-4" />
                      Create First Research Project
                    </Button>
                  </Link>
                </div>
              ) : (
                stats?.recent_projects.map((proj) => (
                  <div
                    key={proj.id}
                    className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-[#071021] p-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          href={`/projects/${proj.id}/workspace`}
                          className="truncate text-base font-semibold text-white hover:text-cyan-300"
                        >
                          {proj.title}
                        </Link>
                        <Badge
                          variant={
                            proj.status === "completed"
                              ? "success"
                              : proj.status === "failed"
                              ? "danger"
                              : proj.status === "running"
                              ? "default"
                              : "neutral"
                          }
                        >
                          {proj.status}
                        </Badge>
                        {proj.is_demo_mode && <Badge variant="warning">Demo Mode</Badge>}
                      </div>
                      <p className="mt-1 truncate text-xs text-slate-400">
                        {proj.domain} &middot; {proj.questions?.[0]?.question_text || "No question recorded"}
                      </p>
                      <div className="mt-2.5 flex items-center gap-3">
                        <Progress value={proj.progress} className="max-w-[200px]" />
                        <span className="text-[11px] font-medium text-slate-400">{proj.progress}%</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <Link href={`/projects/${proj.id}/workspace`}>
                        <Button size="sm" variant="secondary">
                          Open Workspace
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                      <Button
                        size="icon"
                        variant="ghost"
                        title="Delete project"
                        onClick={() => handleDelete(proj.id, proj.title)}
                      >
                        <Trash2 className="h-4 w-4 text-slate-400 hover:text-rose-400" />
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Recent Activity */}
          <Card>
            <CardHeader>
              <CardTitle>Recent Agent Activity</CardTitle>
              <CardDescription>Latest execution updates across your projects.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {!stats?.recent_activity || stats.recent_activity.length === 0 ? (
                <p className="text-xs text-slate-500">
                  Agent activity logs will appear here once you launch a research workflow.
                </p>
              ) : (
                stats.recent_activity.map((act) => (
                  <Link
                    key={act.id}
                    href={`/projects/${act.project_id}/workspace`}
                    className="block rounded-xl border border-slate-800/80 bg-[#071021] p-3 hover:border-cyan-500/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-cyan-300">{act.agent_name}</span>
                      <Badge
                        variant={
                          act.status === "completed"
                            ? "success"
                            : act.status === "failed"
                            ? "danger"
                            : "default"
                        }
                      >
                        {act.status}
                      </Badge>
                    </div>
                    <p className="mt-1 truncate text-xs font-medium text-white">{act.project_title}</p>
                    <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{act.summary}</p>
                  </Link>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
