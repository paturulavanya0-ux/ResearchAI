"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import { FlaskConical, Info, Lightbulb, Play } from "lucide-react";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import type {
  Experiment,
  ResearchHypothesis,
  ResearchProject,
  StatisticalTestResult,
  UploadedDataset,
} from "@/lib/types";

export default function HypothesisAndExperimentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [hypotheses, setHypotheses] = useState<ResearchHypothesis[]>([]);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [datasets, setDatasets] = useState<UploadedDataset[]>([]);

  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [testType, setTestType] = useState("pearson_correlation");
  const [colX, setColX] = useState("");
  const [colY, setColY] = useState("");
  const [customResult, setCustomResult] = useState<StatisticalTestResult | null>(null);
  const [statError, setStatError] = useState<string | null>(null);
  const [runningStat, setRunningStat] = useState(false);

  const loadData = useCallback(async () => {
    const [p, hyps, exps, ds] = await Promise.all([
      api.get<ResearchProject>(`/api/projects/${id}`),
      api.get<ResearchHypothesis[]>(`/api/projects/${id}/hypotheses`),
      api.get<Experiment[]>(`/api/projects/${id}/experiments`),
      api.get<UploadedDataset[]>(`/api/projects/${id}/datasets`),
    ]);
    setProject(p);
    setHypotheses(hyps);
    setExperiments(exps);
    setDatasets(ds);
    if (ds.length > 0 && !selectedDatasetId) {
      setSelectedDatasetId(ds[0].id);
      const cols = ds[0].columns_schema?.map((c) => c.name) || [];
      if (cols.length >= 2) {
        setColX(cols[0]);
        setColY(cols[1]);
      }
    }
  }, [id, selectedDatasetId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const currentDs = datasets.find((d) => d.id === selectedDatasetId);
  const dsColumns = currentDs?.columns_schema?.map((c) => c.name) || [];

  const handleRunCustomTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDatasetId) return;
    setStatError(null);
    setRunningStat(true);
    try {
      const res = await api.post<{ result: StatisticalTestResult }>(
        `/api/projects/${id}/experiments/run-stats`,
        {
          dataset_id: selectedDatasetId,
          test_type: testType,
          col_x: colX || undefined,
          col_y: colY || undefined,
        }
      );
      setCustomResult(res.result);
    } catch (err) {
      setStatError(err instanceof ApiError ? err.message : "Statistical computation failed.");
    } finally {
      setRunningStat(false);
    }
  };

  const latestExp = experiments[0];

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        {/* Hypotheses */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-5 w-5 text-cyan-400" />
              Generated Scientific Hypotheses
            </CardTitle>
            <CardDescription>
              Testable hypotheses with explicit Null (H0) and Alternative (H1) formulations.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {hypotheses.length === 0 ? (
              <p className="text-sm text-slate-400">
                No hypotheses generated yet. Run the multi-agent workflow from the Agent Workspace.
              </p>
            ) : (
              hypotheses.map((h) => (
                <div key={h.id} className="space-y-3 rounded-xl border border-slate-800 bg-[#071021] p-5">
                  <h4 className="text-base font-semibold text-white">{h.title}</h4>
                  <p className="text-sm text-cyan-200">{h.research_hypothesis}</p>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div className="rounded-lg border border-slate-800 bg-[#0b172c] p-3">
                      <div className="text-[11px] font-semibold uppercase text-slate-400">Null Hypothesis (H0)</div>
                      <p className="mt-1 text-xs text-slate-200">{h.null_hypothesis}</p>
                    </div>
                    <div className="rounded-lg border border-cyan-500/30 bg-[#0b172c] p-3">
                      <div className="text-[11px] font-semibold uppercase text-cyan-400">Alternative Hypothesis (H1)</div>
                      <p className="mt-1 text-xs text-slate-200">{h.alternative_hypothesis}</p>
                    </div>
                  </div>

                  <div>
                    <div className="text-xs font-semibold text-slate-300">Scientific Reasoning</div>
                    <p className="mt-1 text-xs leading-relaxed text-slate-400">{h.scientific_reasoning}</p>
                  </div>

                  {h.supporting_evidence.length > 0 && (
                    <div>
                      <div className="text-xs font-semibold text-slate-300">Supporting Evidence</div>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-slate-400">
                        {h.supporting_evidence.map((ev, idx) => (
                          <li key={idx}>{ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Experimental Design & Statistical Findings */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FlaskConical className="h-5 w-5 text-cyan-400" />
              Experiment Design &amp; Statistical Analysis
            </CardTitle>
            <CardDescription>
              Methodology, variable definitions, and real SciPy / Statsmodels computations.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {!latestExp ? (
              <p className="text-sm text-slate-400">
                No experimental protocol generated yet. Run the 7-agent workflow first.
              </p>
            ) : (
              <>
                <div className="flex items-start gap-2.5 rounded-xl border border-blue-500/30 bg-blue-500/10 p-3.5 text-xs text-blue-100">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
                  <span>{latestExp.is_simulated_lab_note}</span>
                </div>

                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-3.5">
                    <div className="text-[11px] font-semibold uppercase text-cyan-400">Independent Variables</div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {latestExp.independent_variables.map((v) => (
                        <Badge key={v} variant="default">{v}</Badge>
                      ))}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-3.5">
                    <div className="text-[11px] font-semibold uppercase text-emerald-400">Dependent Variables</div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {latestExp.dependent_variables.map((v) => (
                        <Badge key={v} variant="success">{v}</Badge>
                      ))}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-3.5">
                    <div className="text-[11px] font-semibold uppercase text-slate-400">Control Variables</div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {latestExp.control_variables.map((v) => (
                        <Badge key={v} variant="neutral">{v}</Badge>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="text-xs font-semibold text-white">Experimental Design</div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{latestExp.experimental_design}</p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                    <div className="text-xs font-semibold text-white">Methodology</div>
                    <p className="mt-1.5 whitespace-pre-line text-xs leading-relaxed text-slate-300">
                      {latestExp.methodology}
                    </p>
                  </div>
                </div>

                {latestExp.recommended_statistical_tests.length > 0 && (
                  <div>
                    <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Recommended Statistical Tests
                    </h4>
                    <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                      {latestExp.recommended_statistical_tests.map((rt, idx) => (
                        <div key={idx} className="rounded-xl border border-slate-800 bg-[#071021] p-3">
                          <div className="text-xs font-semibold text-cyan-300">{rt.name}</div>
                          <p className="mt-1 text-xs text-slate-400">{rt.rationale}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {latestExp.statistical_results?.tests_executed &&
                  latestExp.statistical_results.tests_executed.length > 0 && (
                    <div>
                      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Executed SciPy &amp; Statsmodels Findings
                      </h4>
                      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-[#071021] p-3">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-slate-800 text-slate-400">
                            <tr>
                              <th className="py-2 pr-4">Test</th>
                              <th className="py-2 pr-4">Variables</th>
                              <th className="py-2 pr-4">N</th>
                              <th className="py-2 pr-4">Statistic</th>
                              <th className="py-2 pr-4">p-value</th>
                              <th className="py-2">Significant</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-800/70">
                            {latestExp.statistical_results.tests_executed.map((t, idx) => (
                              <tr key={idx}>
                                <td className="py-2 pr-4 font-medium text-white">{t.test_name}</td>
                                <td className="py-2 pr-4 text-slate-300">{t.variables.join(", ")}</td>
                                <td className="py-2 pr-4">{t.n}</td>
                                <td className="py-2 pr-4">
                                  {t.statistic_label} = {t.statistic ?? "—"}
                                </td>
                                <td className="py-2 pr-4 font-mono">{t.p_value ?? "—"}</td>
                                <td className="py-2">
                                  <Badge variant={t.significant_at_0_05 ? "success" : "neutral"}>
                                    {t.significant_at_0_05 ? "p < 0.05" : "Not Sig."}
                                  </Badge>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                <div className="rounded-xl border border-slate-800 bg-[#071021] p-4">
                  <div className="text-xs font-semibold text-white">Statistical Interpretation</div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{latestExp.interpretation}</p>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        {/* Interactive Targeted Statistical Test Runner */}
        {datasets.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Interactive Statistical Test Runner (SciPy / Statsmodels)</CardTitle>
              <CardDescription>Run custom bivariate hypothesis tests on your uploaded dataset columns.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={handleRunCustomTest} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                <select
                  value={testType}
                  onChange={(e) => setTestType(e.target.value)}
                  className="h-10 rounded-lg border border-slate-700 bg-[#071021] px-3 text-xs text-slate-100"
                >
                  <option value="pearson_correlation">Pearson Correlation</option>
                  <option value="spearman_correlation">Spearman Correlation</option>
                  <option value="ols_regression">OLS Linear Regression</option>
                  <option value="independent_ttest">Welch&apos;s Independent t-test</option>
                  <option value="anova">One-way ANOVA</option>
                  <option value="chi_square">Chi-Square Independence</option>
                </select>
                <select
                  value={colX}
                  onChange={(e) => setColX(e.target.value)}
                  className="h-10 rounded-lg border border-slate-700 bg-[#071021] px-3 text-xs text-slate-100"
                >
                  {dsColumns.map((c) => (
                    <option key={c} value={c}>X / Group: {c}</option>
                  ))}
                </select>
                <select
                  value={colY}
                  onChange={(e) => setColY(e.target.value)}
                  className="h-10 rounded-lg border border-slate-700 bg-[#071021] px-3 text-xs text-slate-100"
                >
                  {dsColumns.map((c) => (
                    <option key={c} value={c}>Y / Outcome: {c}</option>
                  ))}
                </select>
                <Button type="submit" disabled={runningStat}>
                  <Play className="h-3.5 w-3.5" />
                  {runningStat ? "Computing..." : "Run Test"}
                </Button>
              </form>

              {statError && (
                <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                  {statError}
                </div>
              )}

              {customResult && (
                <div className="rounded-xl border border-cyan-500/40 bg-[#071021] p-4 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-cyan-300">{customResult.test_name}</span>
                    <Badge variant={customResult.significant_at_0_05 ? "success" : "neutral"}>
                      p = {customResult.p_value}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-slate-200">{customResult.summary}</p>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </ProjectShell>
  );
}
