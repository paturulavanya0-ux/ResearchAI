"use client";

import React, { use, useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, BarChart3, Download, FileSpreadsheet, UploadCloud } from "lucide-react";
import { ProjectShell } from "@/components/ProjectShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import type { ResearchProject, UploadedDataset } from "@/lib/types";

export default function DataAnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [datasets, setDatasets] = useState<UploadedDataset[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDatasets = useCallback(async () => {
    const [p, ds] = await Promise.all([
      api.get<ResearchProject>(`/api/projects/${id}`),
      api.get<UploadedDataset[]>(`/api/projects/${id}/datasets`),
    ]);
    setProject(p);
    setDatasets(ds);
    if (ds.length > 0 && !selectedId) {
      setSelectedId(ds[0].id);
    }
  }, [id, selectedId]);

  useEffect(() => {
    loadDatasets();
  }, [loadDatasets]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const uploaded = await api.post<UploadedDataset>(`/api/projects/${id}/datasets/upload`, form);
      await loadDatasets();
      setSelectedId(uploaded.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Dataset upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const active = datasets.find((d) => d.id === selectedId) || datasets[0] || null;
  const analysis = active?.latest_analysis;
  const numericStats = analysis?.descriptive_stats?.numeric || {};
  const corrMatrix = analysis?.correlation_matrix || {};
  const corrCols = Object.keys(corrMatrix);

  return (
    <ProjectShell projectId={id} project={project}>
      <div className="space-y-6">
        {/* Upload & Selector */}
        <Card>
          <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-cyan-400" />
                Dataset Upload &amp; Automated Profiling
              </CardTitle>
              <CardDescription>
                Upload CSV or Excel (.xlsx / .xls) files for automated quality checks, descriptive statistics, and charts.
              </CardDescription>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-cyan-500 px-4 py-2 text-sm font-medium text-white shadow-md hover:from-blue-500 hover:to-cyan-400">
              <UploadCloud className="h-4 w-4" />
              {uploading ? "Analyzing..." : "Upload CSV / Excel"}
              <input type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={handleUpload} />
            </label>
          </CardHeader>

          <CardContent className="space-y-4">
            {error && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                {error}
              </div>
            )}

            {datasets.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#071021] p-3">
                <div className="flex flex-wrap items-center gap-2">
                  {datasets.map((ds) => (
                    <button
                      key={ds.id}
                      type="button"
                      onClick={() => setSelectedId(ds.id)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition cursor-pointer ${
                        active?.id === ds.id
                          ? "bg-blue-600 text-white"
                          : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                      }`}
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5" />
                      {ds.original_filename} ({ds.row_count}x{ds.column_count})
                    </button>
                  ))}
                </div>

                {active && (
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => api.downloadFile(`/api/datasets/${active.id}/export?format=json`, `${active.original_filename}_analysis.json`)}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Export JSON
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => api.downloadFile(`/api/datasets/${active.id}/export?format=csv`, `${active.original_filename}_sanitized.csv`)}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Sanitized CSV
                    </Button>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {active && analysis ? (
          <>
            {/* Quality Report & Observations */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Data Quality Report</CardTitle>
                  <CardDescription>{analysis.summary}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex flex-wrap gap-2">
                    <Badge variant="default">Rows: {active.row_count}</Badge>
                    <Badge variant="default">Columns: {active.column_count}</Badge>
                    <Badge variant={analysis.duplicate_count > 0 ? "warning" : "success"}>
                      Duplicates: {analysis.duplicate_count}
                    </Badge>
                    <Badge variant={analysis.missing_value_report.total_missing_cells > 0 ? "warning" : "success"}>
                      Missing: {analysis.missing_value_report.missing_percentage}%
                    </Badge>
                  </div>

                  <div className="space-y-1.5">
                    {analysis.data_quality_issues.length === 0 ? (
                      <p className="text-xs text-emerald-300">No major data-quality anomalies detected.</p>
                    ) : (
                      analysis.data_quality_issues.map((issue, idx) => (
                        <div key={idx} className="flex items-start gap-2 text-xs text-amber-200">
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                          <span>{issue}</span>
                        </div>
                      ))
                    )}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Analytical Observations</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {analysis.observations.map((obs, idx) => (
                    <div key={idx} className="rounded-lg border border-slate-800 bg-[#071021] p-2.5 text-xs text-slate-300">
                      {obs}
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>

            {/* Interactive Recharts Visualizations */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {analysis.chart_data.correlation_bars?.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Top Variable Correlations (Pearson r)</CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={analysis.chart_data.correlation_bars} layout="vertical" margin={{ left: 24 }}>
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

              {analysis.chart_data.distributions?.[0] && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Distribution: {analysis.chart_data.distributions[0].column}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={analysis.chart_data.distributions[0].bins}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="bin" stroke="#94a3b8" fontSize={10} />
                        <YAxis stroke="#94a3b8" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#0b172c", borderColor: "#334155", color: "#f8fafc" }} />
                        <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              )}

              {analysis.chart_data.scatter_pairs?.[0] && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Scatter: {analysis.chart_data.scatter_pairs[0].x_col} vs {analysis.chart_data.scatter_pairs[0].y_col} (r ={" "}
                      {analysis.chart_data.scatter_pairs[0].correlation})
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <ScatterChart>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="x" name={analysis.chart_data.scatter_pairs[0].x_col} stroke="#94a3b8" fontSize={11} />
                        <YAxis dataKey="y" name={analysis.chart_data.scatter_pairs[0].y_col} stroke="#94a3b8" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#0b172c", borderColor: "#334155", color: "#f8fafc" }} />
                        <Scatter data={analysis.chart_data.scatter_pairs[0].points} fill="#22d3ee" />
                      </ScatterChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              )}

              {analysis.chart_data.missingness_chart?.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Column Completeness vs Missing Values</CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={analysis.chart_data.missingness_chart}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="column" stroke="#94a3b8" fontSize={10} />
                        <YAxis stroke="#94a3b8" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#0b172c", borderColor: "#334155", color: "#f8fafc" }} />
                        <Bar dataKey="complete" stackId="a" fill="#10b981" />
                        <Bar dataKey="missing" stackId="a" fill="#f59e0b" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              )}
            </div>

            {/* Statistical Summary Table */}
            {Object.keys(numericStats).length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Descriptive Statistics (Numeric Variables)</CardTitle>
                </CardHeader>
                <CardContent className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        <th className="py-2 pr-4">Variable</th>
                        <th className="py-2 pr-4">Count</th>
                        <th className="py-2 pr-4">Mean</th>
                        <th className="py-2 pr-4">Median</th>
                        <th className="py-2 pr-4">Std Dev</th>
                        <th className="py-2 pr-4">Min</th>
                        <th className="py-2 pr-4">Max</th>
                        <th className="py-2">Outliers</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {Object.entries(numericStats).map(([col, st]) => (
                        <tr key={col}>
                          <td className="py-2 pr-4 font-semibold text-cyan-300">{col}</td>
                          <td className="py-2 pr-4">{st.count}</td>
                          <td className="py-2 pr-4">{st.mean ?? "—"}</td>
                          <td className="py-2 pr-4">{st.median ?? "—"}</td>
                          <td className="py-2 pr-4">{st.std ?? "—"}</td>
                          <td className="py-2 pr-4">{st.min ?? "—"}</td>
                          <td className="py-2 pr-4">{st.max ?? "—"}</td>
                          <td className="py-2">{st.outlier_count ?? 0}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}

            {/* Correlation Matrix */}
            {corrCols.length >= 2 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Correlation Matrix (Pearson r)</CardTitle>
                </CardHeader>
                <CardContent className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        <th className="py-2 pr-4">Variable</th>
                        {corrCols.map((c) => (
                          <th key={c} className="py-2 pr-4">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {corrCols.map((rCol) => (
                        <tr key={rCol}>
                          <td className="py-2 pr-4 font-semibold text-cyan-300">{rCol}</td>
                          {corrCols.map((cCol) => (
                            <td key={cCol} className="py-2 pr-4">
                              {corrMatrix[rCol]?.[cCol] ?? "—"}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}

            {/* Dataset Preview */}
            {active.preview_rows && active.preview_rows.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Dataset Preview (First {active.preview_rows.length} Rows)</CardTitle>
                </CardHeader>
                <CardContent className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        {Object.keys(active.preview_rows[0]).map((col) => (
                          <th key={col} className="py-2 pr-4 whitespace-nowrap">{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {active.preview_rows.map((row, idx) => (
                        <tr key={idx}>
                          {Object.values(row).map((val, cIdx) => (
                            <td key={cIdx} className="py-2 pr-4 whitespace-nowrap text-slate-300">
                              {val === null || val === undefined ? <span className="text-amber-400">NULL</span> : String(val)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}
          </>
        ) : (
          <Card>
            <CardContent className="p-8 text-center text-sm text-slate-400">
              No datasets uploaded to this project yet. Upload a CSV or Excel file above to view profiling, quality checks, and interactive Recharts visualizations.
            </CardContent>
          </Card>
        )}
      </div>
    </ProjectShell>
  );
}
