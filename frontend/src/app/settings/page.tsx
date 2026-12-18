"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, KeyRound, PlugZap, Shield, Trash2, XCircle } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError } from "@/lib/api";
import type { ProviderStatus } from "@/lib/types";

const PROVIDER_META: Record<
  "groq" | "openai" | "anthropic",
  { title: string; defaultModel: string; hint: string }
> = {
  groq: {
    title: "Groq Cloud",
    defaultModel: "llama-3.3-70b-versatile",
    hint: "Fast inference for multi-agent scientific reasoning (gsk_...).",
  },
  openai: {
    title: "OpenAI",
    defaultModel: "gpt-4o-mini",
    hint: "GPT-4o / GPT-4o-mini structured JSON synthesis (sk-...).",
  },
  anthropic: {
    title: "Anthropic Claude",
    defaultModel: "claude-3-5-sonnet-latest",
    hint: "Claude 3.5 Sonnet scientific critique & synthesis (sk-ant-...).",
  },
};

export default function SettingsPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [statuses, setStatuses] = useState<ProviderStatus[]>([]);
  const [keys, setKeys] = useState<Record<string, string>>({ groq: "", openai: "", anthropic: "" });
  const [models, setModels] = useState<Record<string, string>>({
    groq: "llama-3.3-70b-versatile",
    openai: "gpt-4o-mini",
    anthropic: "claude-3-5-sonnet-latest",
  });
  const [testResults, setTestResults] = useState<Record<string, { ok: boolean; msg: string }>>({});
  const [busyProvider, setBusyProvider] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadStatuses = useCallback(async () => {
    const list = await api.get<ProviderStatus[]>("/api/providers");
    setStatuses(list);
    setModels((prev) => {
      const next = { ...prev };
      list.forEach((item) => {
        if (item.model_name) next[item.provider] = item.model_name;
      });
      return next;
    });
  }, []);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/auth");
      return;
    }
    if (user) loadStatuses();
  }, [loading, user, router, loadStatuses]);

  const handleSave = async (provider: "groq" | "openai" | "anthropic") => {
    const apiKey = keys[provider]?.trim();
    if (!apiKey) {
      setError(`Please enter an API key for ${PROVIDER_META[provider].title}.`);
      return;
    }
    setBusyProvider(provider);
    setError(null);
    try {
      const updated = await api.post<ProviderStatus[]>("/api/providers/configure", {
        provider,
        api_key: apiKey,
        model_name: models[provider],
        is_active: true,
      });
      setStatuses(updated);
      setKeys((prev) => ({ ...prev, [provider]: "" }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save provider key.");
    } finally {
      setBusyProvider(null);
    }
  };

  const handleTest = async (provider: "groq" | "openai" | "anthropic") => {
    setBusyProvider(provider);
    setError(null);
    try {
      const res = await api.post<{ success: boolean; message: string }>("/api/providers/test", {
        provider,
        api_key: keys[provider]?.trim() || undefined,
        model_name: models[provider],
      });
      setTestResults((prev) => ({ ...prev, [provider]: { ok: res.success, msg: res.message } }));
      await loadStatuses();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Connection test failed.");
    } finally {
      setBusyProvider(null);
    }
  };

  const handleRemove = async (provider: "groq" | "openai" | "anthropic") => {
    setBusyProvider(provider);
    await api.delete(`/api/providers/${provider}`);
    await loadStatuses();
    setBusyProvider(null);
  };

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-[#060e1f] text-slate-100">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-white sm:text-3xl">AI Provider Configuration</h1>
          <p className="mt-1 text-sm text-slate-400">
            Configure Groq, OpenAI, or Anthropic API keys. Keys are encrypted at rest on the server and never exposed to browser requests.
          </p>
        </div>

        <div className="mb-6 flex items-start gap-3 rounded-2xl border border-cyan-500/30 bg-cyan-500/10 p-4 text-xs text-cyan-100">
          <Shield className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
          <span>
            If no provider key is configured, ResearchMate AI automatically runs in clearly labelled{" "}
            <strong>Demonstration Mode</strong> for narrative synthesis while keeping Crossref/OpenAlex search and SciPy/Statsmodels computations 100% live.
          </span>
        </div>

        {error && (
          <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="space-y-5">
          {(["groq", "openai", "anthropic"] as const).map((prov) => {
            const st = statuses.find((s) => s.provider === prov);
            const meta = PROVIDER_META[prov];
            const tr = testResults[prov];
            return (
              <Card key={prov}>
                <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-lg">
                      <KeyRound className="h-4 w-4 text-cyan-400" />
                      {meta.title}
                    </CardTitle>
                    <CardDescription>{meta.hint}</CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    {st?.configured ? (
                      <Badge variant="success">
                        Configured ({st.source}: {st.masked_key})
                      </Badge>
                    ) : (
                      <Badge variant="neutral">Not Configured</Badge>
                    )}
                  </div>
                </CardHeader>

                <CardContent className="space-y-3">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs text-slate-400">API Key (Encrypted Server-Side)</label>
                      <Input
                        type="password"
                        value={keys[prov]}
                        onChange={(e) => setKeys((prev) => ({ ...prev, [prov]: e.target.value }))}
                        placeholder={st?.configured ? `Stored (${st.masked_key}) — paste new key to replace` : "Paste API key..."}
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs text-slate-400">Model ID</label>
                      <Input
                        value={models[prov]}
                        onChange={(e) => setModels((prev) => ({ ...prev, [prov]: e.target.value }))}
                      />
                    </div>
                  </div>

                  {tr && (
                    <div
                      className={`flex items-center gap-2 rounded-lg border p-2.5 text-xs ${
                        tr.ok
                          ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                          : "border-rose-500/40 bg-rose-500/10 text-rose-200"
                      }`}
                    >
                      {tr.ok ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
                      <span>{tr.msg}</span>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2.5 pt-1">
                    <Button size="sm" disabled={busyProvider === prov} onClick={() => handleSave(prov)}>
                      Save Encrypted Key
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={busyProvider === prov}
                      onClick={() => handleTest(prov)}
                    >
                      <PlugZap className="h-3.5 w-3.5" />
                      Test Connection
                    </Button>
                    {st?.source === "user" && (
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={busyProvider === prov}
                        onClick={() => handleRemove(prov)}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                        Remove Key
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </main>
    </div>
  );
}
