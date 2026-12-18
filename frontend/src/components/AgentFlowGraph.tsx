"use client";

import React, { useMemo } from "react";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  Node,
  Position,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { AgentExecution } from "@/lib/types";

interface AgentFlowGraphProps {
  agents: AgentExecution[];
  revisionCount: number;
}

const NODE_POSITIONS: Record<string, { x: number; y: number }> = {
  research_lead: { x: 20, y: 120 },
  literature_review: { x: 240, y: 40 },
  data_analysis: { x: 240, y: 200 },
  hypothesis_generation: { x: 470, y: 120 },
  experiment: { x: 700, y: 120 },
  critic_validation: { x: 930, y: 120 },
  report_generation: { x: 1160, y: 120 },
};

function statusStyle(status: string): React.CSSProperties {
  if (status === "completed") {
    return {
      background: "#092530",
      border: "1.5px solid #10b981",
      color: "#ecfdf5",
      borderRadius: 12,
      padding: "10px 14px",
      width: 185,
      fontSize: 12,
    };
  }
  if (status === "running") {
    return {
      background: "#0d2548",
      border: "2px solid #22d3ee",
      color: "#ecfeff",
      borderRadius: 12,
      padding: "10px 14px",
      width: 185,
      fontSize: 12,
      boxShadow: "0 0 18px rgba(34,211,238,0.35)",
    };
  }
  if (status === "failed") {
    return {
      background: "#2c0d19",
      border: "1.5px solid #f43f5e",
      color: "#ffe4e6",
      borderRadius: 12,
      padding: "10px 14px",
      width: 185,
      fontSize: 12,
    };
  }
  if (status === "revision_requested") {
    return {
      background: "#2e1f08",
      border: "1.5px solid #f59e0b",
      color: "#fef3c7",
      borderRadius: 12,
      padding: "10px 14px",
      width: 185,
      fontSize: 12,
    };
  }
  return {
    background: "#0c1930",
    border: "1px solid #334155",
    color: "#cbd5e1",
    borderRadius: 12,
    padding: "10px 14px",
    width: 185,
    fontSize: 12,
  };
}

export function AgentFlowGraph({ agents, revisionCount }: AgentFlowGraphProps) {
  const nodes: Node[] = useMemo(() => {
    const byKey = new Map(agents.map((a) => [a.agent_key, a]));
    const keys = [
      "research_lead",
      "literature_review",
      "data_analysis",
      "hypothesis_generation",
      "experiment",
      "critic_validation",
      "report_generation",
    ];
    return keys.map((key, idx) => {
      const a = byKey.get(key);
      const status = a?.status || "pending";
      return {
        id: key,
        position: NODE_POSITIONS[key] || { x: idx * 210, y: 120 },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        style: statusStyle(status),
        data: {
          label: (
            <div className="text-left">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-cyan-400">
                Agent {idx + 1} · {status}
              </div>
              <div className="mt-0.5 font-semibold text-white">
                {a?.agent_name || key}
              </div>
              <div className="mt-1 text-[10px] text-slate-300">{a?.progress ?? 0}% complete</div>
            </div>
          ),
        },
      };
    });
  }, [agents]);

  const edges: Edge[] = useMemo(() => {
    const byKey = new Map(agents.map((a) => [a.agent_key, a]));
    const isRunning = (k: string) => byKey.get(k)?.status === "running";
    const mkEdge = (source: string, target: string, label?: string, dashed = false): Edge => ({
      id: `${source}-${target}`,
      source,
      target,
      label,
      animated: isRunning(source) || isRunning(target),
      markerEnd: { type: MarkerType.ArrowClosed, color: dashed ? "#f59e0b" : "#22d3ee" },
      style: {
        stroke: dashed ? "#f59e0b" : "#22d3ee",
        strokeWidth: 1.8,
        strokeDasharray: dashed ? "5 4" : undefined,
      },
      labelStyle: { fill: "#fde68a", fontSize: 10, fontWeight: 600 },
      labelBgStyle: { fill: "#0b172c", fillOpacity: 0.9 },
    });

    return [
      mkEdge("research_lead", "literature_review"),
      mkEdge("research_lead", "data_analysis"),
      mkEdge("literature_review", "data_analysis"),
      mkEdge("data_analysis", "hypothesis_generation"),
      mkEdge("hypothesis_generation", "experiment"),
      mkEdge("experiment", "critic_validation"),
      mkEdge("critic_validation", "report_generation", "Approved / Final"),
      mkEdge(
        "critic_validation",
        "hypothesis_generation",
        revisionCount > 0 ? `Revision (${revisionCount})` : "Revision Loop",
        true
      ),
    ];
  }, [agents, revisionCount]);

  return (
    <div className="h-[340px] w-full overflow-hidden rounded-2xl border border-slate-800 bg-[#050c1a]">
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#1e293b" gap={20} />
        <Controls className="bg-slate-900 border-slate-700 text-slate-200" />
      </ReactFlow>
    </div>
  );
}
