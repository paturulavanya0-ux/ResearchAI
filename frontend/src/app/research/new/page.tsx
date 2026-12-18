"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight, FileSpreadsheet, Sparkles, UploadCloud } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError } from "@/lib/api";
import type { ResearchProject } from "@/lib/types";

const DOMAINS = [
  "Biomedical & Clinical Science",
  "Environmental & Climate Science",
  "Machine Learning & AI",
  "Economics & Social Science",
  "Materials Science & Engineering",
  "Public Health & Epidemiology",
  "Other Scientific Domain",
];

export default function CreateResearchPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");
  const [domain, setDomain] = useState(DOMAINS[0]);
  const [objectives, setObjectives] = useState("");
  const [aiProvider, setAiProvider] = useState<"groq" | "openai" | "anthropic">("groq");
  const [datasetFile, setDatasetFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/auth");
    }
  }, [loading, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      const project = await api.post<ResearchProject>("/api/projects", {
        title,
        question,
        domain,
        objectives: objectives || undefined,
        ai_provider: aiProvider,
      });

      if (datasetFile) {
        const form = new FormData();
        form.append("file", datasetFile);
        await api.post(`/api/projects/${project.id}/datasets/upload`, form);
      }

      await api.post(`/api/projects/${project.id}/run`, { ai_provider: aiProvider });
      router.push(`/projects/${project.id}/workspace`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to initialize research workflow.");
      setSubmitting(false);
    }
  };

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-[#060e1f] text-slate-100">
      <Navbar />
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-white sm:text-3xl">Launch New Research Investigation</h1>
          <p className="mt-1 text-sm text-slate-400">
            Define your research question, attach an optional CSV/Excel dataset, and deploy all seven AI agents.
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-cyan-400" />
              Research Specification
            </CardTitle>
            <CardDescription>
              The Research Lead Agent will decompose these inputs and coordinate the entire workflow.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {error && (
              <div className="mb-5 flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Research Title</label>
                <Input
                  required
                  minLength={3}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., Impact of Therapeutic Dosage on Inflammatory Biomarkers and Recovery Time"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Primary Research Question</label>
                <Textarea
                  required
                  minLength={10}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="e.g., How does treatment dosage correlate with biomarker reduction and recovery duration across patient cohorts?"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-300">Research Domain</label>
                  <select
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    className="flex h-10 w-full rounded-lg border border-slate-700/90 bg-[#071021] px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                  >
                    {DOMAINS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-300">Preferred AI Provider</label>
                  <select
                    value={aiProvider}
                    onChange={(e) => setAiProvider(e.target.value as "groq" | "openai" | "anthropic")}
                    className="flex h-10 w-full rounded-lg border border-slate-700/90 bg-[#071021] px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                  >
                    <option value="groq">Groq (Llama 3.3 70B)</option>
                    <option value="openai">OpenAI (GPT-4o-mini)</option>
                    <option value="anthropic">Anthropic (Claude 3.5 Sonnet)</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Research Objectives (Optional)
                </label>
                <Textarea
                  value={objectives}
                  onChange={(e) => setObjectives(e.target.value)}
                  placeholder="List specific variables, target outcomes, or methodological goals..."
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Optional Dataset Upload (.csv, .xlsx, .xls &mdash; max 15 MB)
                </label>
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-[#071021] p-6 text-center transition hover:border-cyan-400/60">
                  {datasetFile ? (
                    <div className="flex items-center gap-2 text-sm text-cyan-300">
                      <FileSpreadsheet className="h-5 w-5" />
                      <span>{datasetFile.name}</span>
                      <span className="text-xs text-slate-400">
                        ({(datasetFile.size / 1024).toFixed(1)} KB)
                      </span>
                    </div>
                  ) : (
                    <>
                      <UploadCloud className="mb-2 h-7 w-7 text-slate-400" />
                      <span className="text-sm text-slate-300">Click to attach a CSV or Excel dataset</span>
                      <span className="mt-1 text-xs text-slate-500">
                        You can also upload or swap datasets later in the Data Analysis module.
                      </span>
                    </>
                  )}
                  <input
                    type="file"
                    accept=".csv,.xlsx,.xls"
                    className="hidden"
                    onChange={(e) => setDatasetFile(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              <Button type="submit" size="lg" className="w-full" disabled={submitting}>
                {submitting ? "Launching 7-Agent Workflow..." : "Start Research"}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </form>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
