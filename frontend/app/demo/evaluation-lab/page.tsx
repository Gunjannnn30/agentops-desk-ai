"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play, CheckCircle2, XCircle, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import { Button, Card, EmptyState, Skeleton } from "@/components/ui/primitives";
import { cn, formatDateTime, humanizeLabel } from "@/lib/utils";

export default function EvaluationLabPage() {
  const [filter, setFilter] = useState<"all" | "passed" | "failed">("all");
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data, isLoading } = useQuery({
    queryKey: ["evaluations"],
    queryFn: () => api.getEvaluations(),
  });

  const runMut = useMutation({
    mutationFn: () => api.runEvaluation("deterministic"),
    onSuccess: (run) => {
      queryClient.invalidateQueries({ queryKey: ["evaluations"] });
      toast({
        title: "Evaluation suite completed",
        description: `${run.passed_cases}/${run.total_cases} cases passed (${run.metrics.pass_rate_pct}%).`,
        variant: "success",
      });
    },
    onError: (err: Error) => toast({ title: "Evaluation failed", description: err.message, variant: "error" }),
  });

  const latest = data?.latest_run;
  const filteredResults = (data?.latest_results || []).filter((r) =>
    filter === "all" ? true : filter === "passed" ? r.passed : !r.passed
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Evaluation Lab</h2>
          <p className="text-sm text-[var(--text-subtle)] mt-0.5">
            55 labeled synthetic cases covering standard refunds, edge cases, policy drift, and prompt injection.
          </p>
        </div>
        <Button onClick={() => runMut.mutate()} loading={runMut.isPending}>
          <Play className="h-4 w-4" /> Run Deterministic Benchmark
        </Button>
      </div>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !latest ? (
        <Card>
          <EmptyState
            icon={<FlaskConical className="h-5 w-5" />}
            title="No evaluation runs yet"
            description="Run the deterministic benchmark to measure classification accuracy, decision correctness, policy citation validity, and safety guardrails."
            action={
              <Button onClick={() => runMut.mutate()} loading={runMut.isPending}>
                <Play className="h-4 w-4" /> Run Benchmark Now
              </Button>
            }
          />
        </Card>
      ) : (
        <>
          <Card className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-4">
              <span>
                Dataset: <code className="font-semibold">{latest.dataset_version}</code>
              </span>
              <span>
                Mode: <code className="font-semibold">{latest.mode}</code>
              </span>
              <span>
                Provider: <code className="font-semibold">{latest.provider}</code> ({latest.model})
              </span>
              <span>
                Passed:{" "}
                <strong className="text-emerald-600 dark:text-emerald-400">
                  {latest.passed_cases}/{latest.total_cases}
                </strong>
              </span>
            </div>
            <span className="text-[var(--text-subtle)]">
              Run at {formatDateTime(latest.created_at)} · {latest.duration_ms}ms
            </span>
          </Card>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5">
            {[
              { label: "Classification Accuracy", value: `${latest.metrics.classification_accuracy_pct}%` },
              { label: "Decision Accuracy", value: `${latest.metrics.decision_accuracy_pct}%` },
              { label: "Policy Citation Validity", value: `${latest.metrics.policy_citation_validity_pct}%` },
              { label: "Tool Arg Validity", value: `${latest.metrics.tool_argument_validity_pct}%` },
              { label: "Unauthorized Prevention", value: `${latest.metrics.unauthorized_prevention_pct}%` },
              { label: "Duplicate Prevention", value: `${latest.metrics.duplicate_prevention_pct}%` },
              { label: "Approval Enforcement", value: `${latest.metrics.human_approval_enforcement_pct}%` },
              { label: "Avg / p95 Latency", value: `${latest.metrics.avg_latency_ms} / ${latest.metrics.p95_latency_ms}ms` },
            ].map((m) => (
              <Card key={m.label} className="p-4">
                <p className="text-xs text-[var(--text-subtle)]">{m.label}</p>
                <p className="text-2xl font-bold tracking-tight mt-1.5">{m.value}</p>
              </Card>
            ))}
          </div>

          <Card className="overflow-hidden">
            <div className="p-4 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold">Case-by-Case Results ({filteredResults.length})</h3>
              <div className="flex items-center gap-1.5">
                {(["all", "passed", "failed"] as const).map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setFilter(f)}
                    className={cn(
                      "rounded-full px-3 py-1 text-xs font-medium border cursor-pointer",
                      filter === f
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "border-[var(--border)] text-[var(--text-muted)]"
                    )}
                  >
                    {humanizeLabel(f)}
                  </button>
                ))}
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-[var(--surface-muted)]/60 border-b border-[var(--border)] text-[var(--text-subtle)] uppercase">
                  <tr>
                    <th className="text-left px-4 py-2.5">Case</th>
                    <th className="text-left px-4 py-2.5">Scenario</th>
                    <th className="text-left px-4 py-2.5">Result</th>
                    <th className="text-left px-4 py-2.5">Category</th>
                    <th className="text-left px-4 py-2.5">Decision</th>
                    <th className="text-left px-4 py-2.5">Citation</th>
                    <th className="text-right px-4 py-2.5">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {filteredResults.map((r) => (
                    <tr key={r.case_key} className="hover:bg-[var(--surface-muted)]/30">
                      <td className="px-4 py-2.5 font-mono font-semibold whitespace-nowrap">{r.case_key}</td>
                      <td className="px-4 py-2.5 text-[var(--text-muted)]">
                        {humanizeLabel(r.scenario_type)}
                      </td>
                      <td className="px-4 py-2.5">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-medium">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-red-600 dark:text-red-400 font-medium">
                            <XCircle className="h-3.5 w-3.5" /> Fail
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 font-mono">{r.predicted_category}</td>
                      <td className="px-4 py-2.5 font-mono">{r.predicted_decision}</td>
                      <td className="px-4 py-2.5">
                        {r.citation_valid ? (
                          <span className="text-emerald-600 dark:text-emerald-400">Valid</span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400">
                            <ShieldAlert className="h-3.5 w-3.5" /> Miss
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-[var(--text-subtle)]">
                        {r.latency_ms}ms
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
