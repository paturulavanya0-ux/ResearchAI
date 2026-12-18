"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ArrowLeft,
  BarChart3,
  BookOpen,
  Bot,
  FileText,
  FlaskConical,
  ShieldCheck,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/context/AuthContext";
import type { ResearchProject } from "@/lib/types";

interface ProjectShellProps {
  projectId: string;
  project?: ResearchProject | null;
  children: React.ReactNode;
}

export function ProjectShell({ projectId, project, children }: ProjectShellProps) {
  const { user, loading } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/auth");
    }
  }, [loading, user, router]);

  const navItems = [
    { href: `/projects/${projectId}/workspace`, label: "Agent Workspace", icon: Bot },
    { href: `/projects/${projectId}/literature`, label: "Literature Review", icon: BookOpen },
    { href: `/projects/${projectId}/data`, label: "Data Analysis", icon: BarChart3 },
    { href: `/projects/${projectId}/hypothesis`, label: "Hypothesis & Experiment", icon: FlaskConical },
    { href: `/projects/${projectId}/validation`, label: "Validation", icon: ShieldCheck },
    { href: `/projects/${projectId}/report`, label: "Research Report", icon: FileText },
  ];

  const statusVariant =
    project?.status === "completed"
      ? "success"
      : project?.status === "failed"
      ? "danger"
      : project?.status === "running"
      ? "default"
      : "neutral";

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#060e1f] text-slate-200">
        <Navbar />
        <div className="flex h-[70vh] items-center justify-center text-sm text-slate-400">
          Loading researcher session...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#060e1f] text-slate-100">
      <Navbar />
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800/90 bg-[#0b172c] px-5 py-4">
          <div className="min-w-0 flex-1">
            <Link
              href="/dashboard"
              className="mb-1 inline-flex items-center gap-1.5 text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Dashboard
            </Link>
            <h1 className="truncate text-xl font-bold text-white">
              {project?.title || "Research Project Workspace"}
            </h1>
            <p className="mt-0.5 text-xs text-slate-400">
              Domain: <span className="text-slate-200">{project?.domain || "Loading..."}</span>
              {project?.ai_provider && (
                <>
                  {" · "}Provider: <span className="uppercase text-cyan-300">{project.ai_provider}</span>
                </>
              )}
            </p>
          </div>

          <div className="flex items-center gap-2.5">
            {project?.is_demo_mode && (
              <Badge variant="warning">Demonstration Mode</Badge>
            )}
            <Badge variant={statusVariant}>
              {project?.status ? project.status.toUpperCase() : "LOADING"}
            </Badge>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <aside className="lg:col-span-3">
            <div className="sticky top-24 space-y-1.5 rounded-2xl border border-slate-800/90 bg-[#0b172c] p-3">
              <div className="px-3 py-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                Research Modules
              </div>
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
                      active
                        ? "bg-gradient-to-r from-blue-600/25 to-cyan-500/20 text-cyan-300 border border-cyan-500/30 shadow-sm"
                        : "text-slate-300 hover:bg-slate-800/60 hover:text-white border border-transparent"
                    }`}
                  >
                    <Icon className={`h-4 w-4 ${active ? "text-cyan-400" : "text-slate-400"}`} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </aside>

          <main className="lg:col-span-9 min-w-0">{children}</main>
        </div>
      </div>
    </div>
  );
}
