import { useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import type { ChatResponse } from "../types";

interface AgentInspectorProps {
  meta: Omit<ChatResponse, "thread_id" | "response">;
}

const ROLE_LABELS: Record<string, string> = {
  general_model: "General",
  coding_model: "Coding",
  reasoning_model: "Reasoning",
  vision_model: "Vision",
};

export function AgentInspector({ meta }: AgentInspectorProps) {
  const [expanded, setExpanded] = useState(false);

  const roleLabel = ROLE_LABELS[meta.model_role] || meta.model_role || "Agent";
  const analysis = meta.analysis || {};

  return (
    <div className="mt-3 rounded-xl border border-slate-200/90 bg-slate-50/80 px-3 py-2 text-xs dark:border-slate-700/80 dark:bg-slate-900/60">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full flex-wrap items-center justify-between gap-2 text-left"
      >
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${
              meta.verified
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
            }`}
          >
            {meta.verified ? (
              <CheckCircle2 className="h-3.5 w-3.5" />
            ) : (
              <ShieldAlert className="h-3.5 w-3.5" />
            )}
            {meta.verified ? "PASS" : "UNVERIFIED"}
            {meta.verification_attempts > 1
              ? ` (${meta.verification_attempts}x)`
              : ""}
          </span>

          <span className="inline-flex items-center gap-1 rounded-full bg-indigo-500/10 px-2 py-0.5 font-medium text-indigo-700 dark:text-indigo-300">
            <Cpu className="h-3 w-3" />
            {roleLabel} · {meta.model_name}
          </span>

          {meta.tools_used.length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-200/80 px-2 py-0.5 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
              <Wrench className="h-3 w-3" />
              {meta.tools_used.join(", ")}
            </span>
          )}
        </div>

        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
          <span>Inspector</span>
          {expanded ? (
            <ChevronUp className="h-3.5 w-3.5" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" />
          )}
        </span>
      </button>

      {expanded && (
        <div className="mt-2.5 grid gap-2 border-t border-slate-200/80 pt-2.5 text-[12px] text-slate-600 dark:border-slate-700/80 dark:text-slate-300 sm:grid-cols-2">
          <div>
            <div className="font-semibold text-slate-800 dark:text-slate-200">
              Query Analysis
            </div>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {analysis.task_type && (
                <span className="rounded bg-white px-1.5 py-0.5 ring-1 ring-slate-200 dark:bg-slate-800 dark:ring-slate-700">
                  task: {analysis.task_type}
                </span>
              )}
              {analysis.complexity && (
                <span className="rounded bg-white px-1.5 py-0.5 ring-1 ring-slate-200 dark:bg-slate-800 dark:ring-slate-700">
                  complexity: {analysis.complexity}
                </span>
              )}
              {analysis.needs_rag && (
                <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 font-medium text-cyan-700 dark:text-cyan-300">
                  RAG
                </span>
              )}
              {analysis.needs_vision && (
                <span className="rounded bg-purple-500/15 px-1.5 py-0.5 font-medium text-purple-700 dark:text-purple-300">
                  Vision
                </span>
              )}
              {analysis.needs_tools && (
                <span className="rounded bg-amber-500/15 px-1.5 py-0.5 font-medium text-amber-700 dark:text-amber-300">
                  Tools
                </span>
              )}
            </div>
          </div>

          <div>
            <div className="font-semibold text-slate-800 dark:text-slate-200">
              Verification Details
            </div>
            <p className="mt-1 text-slate-600 dark:text-slate-400">
              {meta.verification_reason || "No details recorded."} · Attempts:{" "}
              {meta.verification_attempts}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
