"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Workflow, ChevronDown, ChevronRight, Wrench, ShieldAlert, PauseCircle, CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api";
import { Card, EmptyState, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/utils";

function RunEventsPanel({ runId }: { runId: string }) {
  const { data, isLoading } = useQuery({
    queryKey: ["agent-run", runId],
    queryFn: () => api.getAgentRun(runId),
  });

  if (isLoading) return <Skeleton className="h-24 mt-3" />;
  if (!data) return null;

  return (
    <div className="mt-4 pt-4 border-t border-[var(--border)] space-y-2">
      <div className="flex flex-wrap gap-3 text-[11px] font-mono text-[var(--text-subtle)] mb-2">
        <span>thread: {data.thread_id}</span>
        <span>trace: {data.trace_id}</span>
      </div>
      {data.events.map((evt) => (
        <div
          key={evt.id}
          className="flex items-start gap-2.5 rounded-lg bg-[var(--surface-muted)] p-2.5 text-xs"
        >
          {evt.event_type === "security" ? (
            <ShieldAlert className="h-3.5 w-3.5 text-red-500 mt-0.5 shrink-0" />
          ) : evt.event_type === "interrupt" ? (
            <PauseCircle className="h-3.5 w-3.5 text-amber-500 mt-0.5 shrink-0" />
          ) : evt.event_type === "tool_call" ? (
            <Wrench className="h-3.5 w-3.5 text-indigo-500 mt-0.5 shrink-0" />
          ) : (
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 mt-0.5 shrink-0" />
          )}
          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono font-semibold">
                {evt.seq}. {evt.node_name}
              </span>
              <span className="text-[10px] text-[var(--text-subtle)]">
                {evt.duration_ms !== null ? `${evt.duration_ms}ms` : evt.event_type}
              </span>
            </div>
            <p className="text-[var(--text-muted)] mt-0.5">{evt.summary}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function AgentRunsPage() {
  const [expanded, setExpanded] = useState<string | null>(null);
  const { data: runs, isLoading } = useQuery({
    queryKey: ["agent-runs"],
    queryFn: () => api.listAgentRuns(),
  });

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Agent Run History</h2>
        <p className="text-sm text-[var(--text-subtle)] mt-0.5">
          Checkpointed LangGraph executions persisted in SQL. Click any run to inspect its event timeline.
        </p>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-20" />
          ))}
        </div>
      ) : !runs || runs.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Workflow className="h-5 w-5" />}
            title="No agent runs recorded yet"
            description="Launch an investigation from the Ticket Inbox to record checkpointed LangGraph runs."
            action={
              <Link
                href="/demo/tickets"
                className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                Open Ticket Inbox
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {runs.map((r) => {
            const isOpen = expanded === r.id;
            return (
              <Card key={r.id} className="p-4">
                <button
                  type="button"
                  onClick={() => setExpanded(isOpen ? null : r.id)}
                  className="w-full text-left flex flex-col sm:flex-row sm:items-center justify-between gap-3 cursor-pointer"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    {isOpen ? (
                      <ChevronDown className="h-4 w-4 text-[var(--text-subtle)] shrink-0" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-[var(--text-subtle)] shrink-0" />
                    )}
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold">{r.id}</span>
                        <StatusBadge status={r.status} />
                        <span className="text-[11px] text-[var(--text-subtle)]">
                          {r.provider} · {r.model || "rules"}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--text-subtle)] mt-1">
                        Started {formatDateTime(r.started_at)} · Node:{" "}
                        <code className="text-[var(--text)]">{r.current_node || "—"}</code>
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-4 text-xs text-[var(--text-muted)] shrink-0 pl-7 sm:pl-0">
                    <span>{r.tool_call_count} tools</span>
                    <span>{r.duration_ms !== null ? `${r.duration_ms}ms` : "paused"}</span>
                    <span>{r.estimated_cost_usd !== null ? `$${r.estimated_cost_usd.toFixed(4)}` : "$0 (demo)"}</span>
                  </div>
                </button>
                {isOpen && <RunEventsPanel runId={r.id} />}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
