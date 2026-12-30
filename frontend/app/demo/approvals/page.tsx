"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, CheckCircle2, XCircle, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import type { ApprovalRequest } from "@/lib/types";
import {
  Button,
  Card,
  EmptyState,
  Modal,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { cn, formatCurrency, formatRelativeTime, humanizeLabel } from "@/lib/utils";

export default function ApprovalsPage() {
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<ApprovalRequest | null>(null);
  const [mode, setMode] = useState<"approve" | "reject" | null>(null);
  const [confirmSandbox, setConfirmSandbox] = useState(false);
  const [note, setNote] = useState("");
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data, isLoading } = useQuery({
    queryKey: ["approvals", filter],
    queryFn: () => api.listApprovals(filter),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["approvals"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    queryClient.invalidateQueries({ queryKey: ["tickets"] });
  };

  const approveMut = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("No approval selected.");
      return api.approveProposal(selected.id, {
        proposal_version: selected.proposal_version,
        proposal_hash: selected.proposal_hash,
        reviewer_note: note || undefined,
        confirm_sandbox_action: selected.action_type === "sandbox_refund" ? confirmSandbox : true,
      });
    },
    onSuccess: () => {
      setSelected(null);
      setMode(null);
      setConfirmSandbox(false);
      setNote("");
      invalidate();
      toast({
        title: "Approval confirmed",
        description: "Workflow resumed from LangGraph checkpoint.",
        variant: "success",
      });
    },
    onError: (err: Error) => toast({ title: "Approval failed", description: err.message, variant: "error" }),
  });

  const rejectMut = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("No approval selected.");
      return api.rejectProposal(selected.id, {
        proposal_version: selected.proposal_version,
        reason: note,
      });
    },
    onSuccess: () => {
      setSelected(null);
      setMode(null);
      setNote("");
      invalidate();
      toast({ title: "Proposal rejected", variant: "info" });
    },
    onError: (err: Error) => toast({ title: "Rejection failed", description: err.message, variant: "error" }),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Human Approval Center</h2>
          <p className="text-sm text-[var(--text-subtle)] mt-0.5">
            Every sandbox action requires explicit approval bound to exact proposal version &amp; hash.
          </p>
        </div>
        <div className="flex items-center gap-1.5 flex-wrap shrink-0">
          {["all", "pending", "approved", "rejected", "superseded"].map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setFilter(s)}
              className={cn(
                "rounded-full px-3 py-1 text-xs font-medium border cursor-pointer whitespace-nowrap",
                filter === s
                  ? "bg-indigo-600 text-white border-indigo-600"
                  : "border-[var(--border)] text-[var(--text-muted)] hover:bg-[var(--surface-muted)]"
              )}
            >
              {humanizeLabel(s)}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      ) : !data || data.length === 0 ? (
        <Card>
          <EmptyState
            icon={<ShieldCheck className="h-5 w-5" />}
            title="No approval requests"
            description="Open any ticket in the Ticket Inbox and run an agent investigation to create a version-bound approval request."
            action={
              <Link href="/demo/tickets">
                <Button variant="outline" size="sm">
                  Go to Ticket Inbox
                </Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="space-y-4">
          {data.map((apr) => (
            <Card key={apr.id} className="p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="space-y-1 flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                      {apr.ticket_number}
                    </span>
                    <StatusBadge status={apr.status} />
                    <span className="rounded bg-[var(--surface-muted)] px-2 py-0.5 font-mono text-[10px] text-[var(--text-subtle)]">
                      v{apr.proposal_version} · {apr.proposal_hash.slice(0, 10)}
                    </span>
                    <span
                      className={cn(
                        "rounded px-2 py-0.5 text-[10px] font-medium uppercase",
                        apr.risk_level === "high"
                          ? "bg-red-500/15 text-red-600 dark:text-red-300"
                          : apr.risk_level === "medium"
                            ? "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                            : "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                      )}
                    >
                      {apr.risk_level} risk
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold">{apr.ticket_subject}</h3>
                  <p className="text-xs text-[var(--text-muted)]">{apr.reason}</p>
                </div>

                <div className="text-right shrink-0">
                  <p className="text-xs text-[var(--text-subtle)]">{humanizeLabel(apr.action_type)}</p>
                  <p className="text-lg font-bold tracking-tight">
                    {apr.proposed_amount_cents !== null
                      ? formatCurrency(apr.proposed_amount_cents, apr.currency)
                      : "No refund"}
                  </p>
                  <p className="text-[10px] text-[var(--text-subtle)]">
                    {formatRelativeTime(apr.created_at)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[var(--border)]">
                <div className="flex flex-wrap gap-1.5">
                  {apr.policy_references.slice(0, 3).map((r, i) => (
                    <span
                      key={i}
                      className="rounded-md bg-[var(--surface-muted)] px-2 py-0.5 text-[11px] text-[var(--text-muted)]"
                    >
                      {r.slug} v{r.version_number}
                    </span>
                  ))}
                </div>
                <div className="flex items-center gap-2">
                  <Link href={`/demo/tickets/${apr.ticket_id}`}>
                    <Button variant="ghost" size="sm">
                      Inspect <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </Link>
                  {apr.status === "pending" && (
                    <>
                      <Button
                        variant="success"
                        size="sm"
                        onClick={() => {
                          setSelected(apr);
                          setMode("approve");
                          setConfirmSandbox(false);
                          setNote("");
                        }}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => {
                          setSelected(apr);
                          setMode("reject");
                          setNote("");
                        }}
                      >
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={Boolean(selected && mode)}
        onClose={() => {
          setSelected(null);
          setMode(null);
        }}
        title={mode === "approve" ? "Confirm Approval" : "Reject Proposal"}
        description={
          selected ? `${selected.ticket_number} · Proposal v${selected.proposal_version}` : undefined
        }
      >
        <div className="space-y-4">
          {mode === "approve" && selected?.action_type === "sandbox_refund" && (
            <label className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs cursor-pointer">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={confirmSandbox}
                onChange={(e) => setConfirmSandbox(e.target.checked)}
              />
              <span>
                Confirm simulated refund of{" "}
                <strong>{formatCurrency(selected.proposed_amount_cents, selected.currency)}</strong>{" "}
                for {selected.order_number}. No real funds transfer.
              </span>
            </label>
          )}
          <label className="block space-y-1 text-xs font-medium">
            {mode === "approve" ? "Reviewer Note (optional)" : "Rejection Reason (required)"}
            <Textarea
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Document your decision rationale..."
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              onClick={() => {
                setSelected(null);
                setMode(null);
              }}
            >
              Cancel
            </Button>
            {mode === "approve" ? (
              <Button
                variant="success"
                loading={approveMut.isPending}
                disabled={selected?.action_type === "sandbox_refund" && !confirmSandbox}
                onClick={() => approveMut.mutate()}
              >
                Approve
              </Button>
            ) : (
              <Button
                variant="danger"
                loading={rejectMut.isPending}
                disabled={note.trim().length < 3}
                onClick={() => rejectMut.mutate()}
              >
                Reject
              </Button>
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
