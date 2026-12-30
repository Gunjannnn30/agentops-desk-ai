"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Play,
  ShieldCheck,
  ShieldAlert,
  XCircle,
  Edit3,
  AlertTriangle,
  FileText,
  Package,
  Clock,
  CheckCircle2,
  Lock,
  Sparkles,
  Wrench,
  PauseCircle,
  Mail,
} from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { cn, formatCurrency, formatDateTime, humanizeLabel } from "@/lib/utils";

export default function TicketWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [approveOpen, setApproveOpen] = useState(false);
  const [confirmSandbox, setConfirmSandbox] = useState(false);
  const [approveNote, setApproveNote] = useState("");
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [reviseOpen, setReviseOpen] = useState(false);
  const [reviseAmountDollars, setReviseAmountDollars] = useState("");
  const [reviseReply, setReviseReply] = useState("");
  const [reviseNote, setReviseNote] = useState("");
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState(
    "Escalating to senior support specialist for manual verification."
  );

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["ticket", id],
    queryFn: () => api.getTicket(id),
    enabled: Boolean(id),
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["ticket", id] });
    queryClient.invalidateQueries({ queryKey: ["tickets"] });
    queryClient.invalidateQueries({ queryKey: ["approvals"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    queryClient.invalidateQueries({ queryKey: ["analytics"] });
    queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
  };

  const investigateMutation = useMutation({
    mutationFn: () => api.investigateTicket(id),
    onSuccess: (run) => {
      invalidateAll();
      toast({
        title: "Agent investigation paused for review",
        description: `Completed ${run.tool_call_count} tool calls and checkpointed at human_review.`,
        variant: "success",
      });
    },
    onError: (err: Error) => {
      toast({ title: "Investigation failed", description: err.message, variant: "error" });
    },
  });

  const activeApproval = data?.approvals.find((a) => a.status === "pending") || data?.approvals[0];

  const approveMutation = useMutation({
    mutationFn: () => {
      if (!activeApproval) throw new Error("No active proposal found.");
      return api.approveProposal(activeApproval.id, {
        proposal_version: activeApproval.proposal_version,
        proposal_hash: activeApproval.proposal_hash,
        reviewer_note: approveNote || undefined,
        confirm_sandbox_action:
          activeApproval.action_type === "sandbox_refund" ? confirmSandbox : true,
      });
    },
    onSuccess: () => {
      setApproveOpen(false);
      setConfirmSandbox(false);
      setApproveNote("");
      invalidateAll();
      toast({
        title: "Proposal approved & resumed",
        description: "LangGraph resumed from checkpoint and executed the sandbox step once.",
        variant: "success",
      });
    },
    onError: (err: Error) => {
      toast({ title: "Approval blocked", description: err.message, variant: "error" });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () => {
      if (!activeApproval) throw new Error("No active proposal found.");
      return api.rejectProposal(activeApproval.id, {
        proposal_version: activeApproval.proposal_version,
        reason: rejectReason,
      });
    },
    onSuccess: () => {
      setRejectOpen(false);
      setRejectReason("");
      invalidateAll();
      toast({
        title: "Proposal rejected",
        description: "No sandbox action was executed.",
        variant: "info",
      });
    },
    onError: (err: Error) => {
      toast({ title: "Rejection failed", description: err.message, variant: "error" });
    },
  });

  const reviseMutation = useMutation({
    mutationFn: () => {
      if (!activeApproval) throw new Error("No active proposal found.");
      const cents =
        reviseAmountDollars.trim() !== ""
          ? Math.round(Number(reviseAmountDollars) * 100)
          : undefined;
      return api.reviseProposal(activeApproval.id, {
        proposal_version: activeApproval.proposal_version,
        proposed_amount_cents: cents,
        proposed_reply: reviseReply.trim() || undefined,
        reviewer_note: reviseNote,
      });
    },
    onSuccess: (next) => {
      setReviseOpen(false);
      setReviseNote("");
      invalidateAll();
      toast({
        title: `Created proposal v${next.proposal_version}`,
        description: "Previous approval hash invalidated. Review and approve the updated version.",
        variant: "info",
      });
    },
    onError: (err: Error) => {
      toast({ title: "Revision failed", description: err.message, variant: "error" });
    },
  });

  const escalateMutation = useMutation({
    mutationFn: () => api.escalateTicket(id, escalateReason),
    onSuccess: () => {
      setEscalateOpen(false);
      invalidateAll();
      toast({
        title: "Ticket escalated",
        description: "Routed to senior support specialist; pending approvals superseded.",
        variant: "info",
      });
    },
    onError: (err: Error) => {
      toast({ title: "Escalation failed", description: err.message, variant: "error" });
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-16" />
        <div className="grid lg:grid-cols-12 gap-5">
          <Skeleton className="h-96 lg:col-span-5" />
          <Skeleton className="h-96 lg:col-span-7" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm text-[var(--text-muted)]">Could not load ticket workspace.</p>
        <Button onClick={() => refetch()} className="mt-3">
          Retry
        </Button>
      </Card>
    );
  }

  const { ticket, order, latest_run: latestRun, actions, audit_events: auditEvents } = data;
  const canInvestigate = ticket.status !== "resolved";
  const canReview = activeApproval?.status === "pending";

  const openRevise = () => {
    if (!activeApproval) return;
    setReviseAmountDollars(
      activeApproval.proposed_amount_cents !== null
        ? (activeApproval.proposed_amount_cents / 100).toFixed(2)
        : ""
    );
    setReviseReply(activeApproval.proposed_reply);
    setReviseNote("");
    setReviseOpen(true);
  };

  return (
    <div className="space-y-5">
      {/* Top Action Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1 min-w-0">
          <Link
            href="/demo/tickets"
            className="inline-flex items-center gap-1 text-xs text-[var(--text-subtle)] hover:text-[var(--text)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Ticket Inbox
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-sm font-semibold text-indigo-600 dark:text-indigo-400">
              {ticket.ticket_number}
            </span>
            <StatusBadge status={ticket.status} />
            {ticket.security_flagged && (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-500/15 border border-red-500/30 px-2.5 py-0.5 text-xs font-medium text-red-700 dark:text-red-300">
                <ShieldAlert className="h-3.5 w-3.5" /> Security Flagged
              </span>
            )}
          </div>
          <h2 className="text-lg sm:text-xl font-semibold tracking-tight">{ticket.subject}</h2>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            onClick={() => investigateMutation.mutate()}
            loading={investigateMutation.isPending}
            disabled={!canInvestigate}
          >
            <Play className="h-3.5 w-3.5" />
            {latestRun ? "Re-run Investigation" : "Run Investigation"}
          </Button>
          <Button
            variant="outline"
            disabled={!canInvestigate || ticket.status === "escalated"}
            onClick={() => setEscalateOpen(true)}
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Escalate
          </Button>
        </div>
      </div>

      {/* Two-Column Workspace */}
      <div className="grid lg:grid-cols-12 gap-5 items-start">
        {/* LEFT COLUMN: Conversation, Customer & Order, Draft Reply, Audit Trail */}
        <div className="lg:col-span-5 space-y-5">
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Original Customer Message</h3>
              <span className="text-xs text-[var(--text-subtle)]">
                {formatDateTime(ticket.created_at)}
              </span>
            </div>
            <div className="rounded-lg bg-[var(--surface-muted)] p-4 text-sm text-[var(--text)] leading-relaxed whitespace-pre-wrap">
              {data.message}
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--text-subtle)] pt-1">
              <span>
                Customer: <strong className="text-[var(--text)]">{ticket.customer_name}</strong>
              </span>
              <span>Category: {humanizeLabel(ticket.category)}</span>
              <span>Priority: {humanizeLabel(ticket.priority)}</span>
            </div>
          </Card>

          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 text-indigo-500" />
              <h3 className="text-sm font-semibold">Simulated Order Record</h3>
              <span className="ml-auto rounded bg-amber-500/10 text-amber-700 dark:text-amber-300 text-[10px] font-medium px-2 py-0.5">
                Sandbox DB
              </span>
            </div>
            {order ? (
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <p className="text-[var(--text-subtle)]">Order ID</p>
                  <p className="font-mono font-medium mt-0.5">{order.order_number}</p>
                </div>
                <div>
                  <p className="text-[var(--text-subtle)]">Amount</p>
                  <p className="font-semibold mt-0.5">
                    {formatCurrency(order.amount_cents, order.currency)}
                  </p>
                </div>
                <div className="col-span-2">
                  <p className="text-[var(--text-subtle)]">Item</p>
                  <p className="font-medium mt-0.5">{order.item_name}</p>
                </div>
                <div>
                  <p className="text-[var(--text-subtle)]">Delivery Status</p>
                  <p className="font-medium mt-0.5">{humanizeLabel(order.delivery_status)}</p>
                </div>
                <div>
                  <p className="text-[var(--text-subtle)]">Refund Status</p>
                  <p className="font-medium mt-0.5">{humanizeLabel(order.refund_status)}</p>
                </div>
                <div>
                  <p className="text-[var(--text-subtle)]">Eligible Remaining</p>
                  <p className="font-semibold text-emerald-600 dark:text-emerald-400 mt-0.5">
                    {formatCurrency(order.eligible_refund_cents, order.currency)}
                  </p>
                </div>
                <div>
                  <p className="text-[var(--text-subtle)]">Refunded So Far</p>
                  <p className="font-medium mt-0.5">
                    {formatCurrency(order.refunded_cents, order.currency)}
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-subtle)]">
                No matching order found for reference{" "}
                <code>{ticket.order_number_ref || "none"}</code>.
              </p>
            )}
          </Card>

          {data.draft_reply && (
            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold flex items-center gap-2">
                  <Mail className="h-4 w-4 text-indigo-500" />
                  Drafted Customer Reply
                </h3>
                <span className="text-[10px] rounded bg-[var(--surface-muted)] px-2 py-0.5 text-[var(--text-subtle)]">
                  Not sent (sandbox)
                </span>
              </div>
              <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-[var(--text-muted)] bg-[var(--surface-muted)] rounded-lg p-3.5">
                {data.draft_reply}
              </pre>
            </Card>
          )}

          {/* Audit Trail */}
          <Card className="p-5 space-y-3">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Clock className="h-4 w-4 text-[var(--text-subtle)]" />
              Immutable Audit Trail ({auditEvents.length})
            </h3>
            {auditEvents.length === 0 ? (
              <p className="text-xs text-[var(--text-subtle)]">No audit events recorded yet.</p>
            ) : (
              <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {auditEvents.map((ae) => (
                  <div
                    key={ae.id}
                    className="text-xs border-l-2 border-[var(--border-strong)] pl-3 py-0.5"
                  >
                    <p className="font-medium text-[var(--text)]">{humanizeLabel(ae.action)}</p>
                    <p className="text-[var(--text-subtle)] mt-0.5">{ae.summary}</p>
                    <p className="text-[10px] text-[var(--text-subtle)] mt-0.5">
                      {ae.actor} · {formatDateTime(ae.created_at)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* RIGHT COLUMN: Proposal & HITL Bar, Citations, Action Executions, LangGraph Timeline */}
        <div className="lg:col-span-7 space-y-5">
          {/* Resolution Proposal & Approval Controls */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-indigo-500" />
                Resolution Proposal &amp; Human Review
              </h3>
              {activeApproval && (
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-[var(--text-subtle)]">
                    v{activeApproval.proposal_version} · {activeApproval.proposal_hash.slice(0, 10)}
                  </span>
                  <StatusBadge status={activeApproval.status} />
                </div>
              )}
            </div>

            {!activeApproval ? (
              <EmptyState
                icon={<Sparkles className="h-5 w-5" />}
                title="No investigation run yet"
                description="Click 'Run Investigation' above to launch the stateful LangGraph workflow, retrieve policies, query the order ledger, and pause at human approval."
                action={
                  <Button
                    onClick={() => investigateMutation.mutate()}
                    loading={investigateMutation.isPending}
                    disabled={!canInvestigate}
                  >
                    <Play className="h-3.5 w-3.5" /> Run Investigation
                  </Button>
                }
              />
            ) : (
              <div className="space-y-4">
                <div className="grid sm:grid-cols-3 gap-3 rounded-lg bg-[var(--surface-muted)] p-3.5 text-xs">
                  <div>
                    <p className="text-[var(--text-subtle)]">Proposed Action</p>
                    <p className="font-semibold text-[var(--text)] mt-0.5">
                      {humanizeLabel(activeApproval.action_type)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[var(--text-subtle)]">Sandbox Amount</p>
                    <p className="font-semibold text-[var(--text)] mt-0.5">
                      {activeApproval.proposed_amount_cents !== null
                        ? formatCurrency(
                            activeApproval.proposed_amount_cents,
                            activeApproval.currency
                          )
                        : "N/A"}
                    </p>
                  </div>
                  <div>
                    <p className="text-[var(--text-subtle)]">Eligibility / Risk</p>
                    <p className="font-semibold text-[var(--text)] mt-0.5">
                      {humanizeLabel(activeApproval.eligibility_status)} ·{" "}
                      {humanizeLabel(activeApproval.risk_level)}
                    </p>
                  </div>
                </div>

                <div className="space-y-1.5 text-xs">
                  <p className="font-semibold text-[var(--text)]">Observable Evidence Explanation</p>
                  <p className="text-[var(--text-muted)] leading-relaxed">{activeApproval.reason}</p>
                  <p className="text-[var(--text-subtle)] leading-relaxed">
                    {activeApproval.evidence_summary}
                  </p>
                </div>

                {/* Human Approval Controls */}
                {canReview ? (
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]">
                    <Button variant="success" onClick={() => setApproveOpen(true)}>
                      <CheckCircle2 className="h-4 w-4" />
                      Approve {activeApproval.action_type === "sandbox_refund" ? "Sandbox Refund" : "Action"}
                    </Button>
                    <Button variant="outline" onClick={openRevise}>
                      <Edit3 className="h-4 w-4" />
                      Revise Proposal
                    </Button>
                    <Button variant="danger" onClick={() => setRejectOpen(true)}>
                      <XCircle className="h-4 w-4" />
                      Reject
                    </Button>
                  </div>
                ) : (
                  <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/60 p-3 text-xs text-[var(--text-muted)] flex items-center gap-2">
                    <Lock className="h-4 w-4 shrink-0 text-[var(--text-subtle)]" />
                    <span>
                      Proposal v{activeApproval.proposal_version} is{" "}
                      <strong>{humanizeLabel(activeApproval.status)}</strong>
                      {activeApproval.reviewer_note ? ` — "${activeApproval.reviewer_note}"` : "."}
                    </span>
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Executed Sandbox Actions */}
          {actions.length > 0 && (
            <Card className="p-5 space-y-3 border-emerald-500/30">
              <h3 className="text-sm font-semibold flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
                <CheckCircle2 className="h-4 w-4" />
                Executed Sandbox Actions ({actions.length})
              </h3>
              <div className="space-y-2.5">
                {actions.map((act) => (
                  <div
                    key={act.id}
                    className="rounded-lg bg-emerald-500/10 border border-emerald-500/20 p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--text)]">
                        {humanizeLabel(act.action_type)}
                        {act.amount_cents ? ` · ${formatCurrency(act.amount_cents, act.currency)}` : ""}
                      </span>
                      <StatusBadge status={act.status} />
                    </div>
                    <p className="text-[var(--text-muted)]">{act.result_summary}</p>
                    <p className="font-mono text-[10px] text-[var(--text-subtle)]">
                      Idempotency Key: {act.idempotency_key}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Policy Citations */}
          <Card className="p-5 space-y-3">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <FileText className="h-4 w-4 text-indigo-500" />
              Retrieved Policy Evidence &amp; Citations
            </h3>
            {!activeApproval || activeApproval.policy_references.length === 0 ? (
              <p className="text-xs text-[var(--text-subtle)]">
                Policy excerpts cited during investigation will appear here with exact version tags.
              </p>
            ) : (
              <div className="space-y-3">
                {activeApproval.policy_references.map((ref, idx) => (
                  <div
                    key={`${ref.slug}-${idx}`}
                    className="rounded-lg border border-[var(--border)] p-3.5 text-xs space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--text)]">
                        {ref.title} · {ref.section_title}
                      </span>
                      <span className="font-mono text-[10px] rounded bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 px-2 py-0.5">
                        v{ref.version_number} · score {ref.score}
                      </span>
                    </div>
                    <p className="text-[var(--text-muted)] leading-relaxed">{ref.excerpt}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* LangGraph Event Timeline */}
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Wrench className="h-4 w-4 text-indigo-500" />
                Agent Investigation Timeline
              </h3>
              {latestRun && (
                <span className="font-mono text-[10px] text-[var(--text-subtle)]">
                  trace {latestRun.trace_id} · {latestRun.tool_call_count} tools
                </span>
              )}
            </div>
            {!latestRun || latestRun.events.length === 0 ? (
              <p className="text-xs text-[var(--text-subtle)]">
                Run the investigation to inspect every LangGraph node transition and tool result.
              </p>
            ) : (
              <ol className="space-y-2.5">
                {latestRun.events.map((evt) => (
                  <li
                    key={evt.id}
                    className={cn(
                      "flex items-start gap-3 rounded-lg border p-3 text-xs",
                      evt.event_type === "security"
                        ? "border-red-500/40 bg-red-500/10"
                        : evt.event_type === "interrupt"
                          ? "border-amber-500/40 bg-amber-500/10"
                          : "border-[var(--border)] bg-[var(--surface)]"
                    )}
                  >
                    <div className="mt-0.5 shrink-0">
                      {evt.event_type === "security" ? (
                        <ShieldAlert className="h-4 w-4 text-red-500" />
                      ) : evt.event_type === "interrupt" ? (
                        <PauseCircle className="h-4 w-4 text-amber-500" />
                      ) : evt.event_type === "tool_call" ? (
                        <Wrench className="h-4 w-4 text-indigo-500" />
                      ) : (
                        <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                      )}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-[var(--text)]">
                          {evt.seq}. {evt.node_name}
                        </span>
                        <span className="text-[10px] text-[var(--text-subtle)]">
                          {evt.duration_ms !== null ? `${evt.duration_ms}ms` : evt.event_type}
                        </span>
                      </div>
                      <p className="text-[var(--text-muted)] mt-0.5 leading-relaxed">
                        {evt.summary}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
      </div>

      {/* Approve Confirmation Modal */}
      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title="Confirm Human Approval"
        description={
          activeApproval
            ? `Bound to Proposal v${activeApproval.proposal_version} (hash ${activeApproval.proposal_hash.slice(0, 12)}...)`
            : undefined
        }
      >
        <div className="space-y-4">
          {activeApproval?.action_type === "sandbox_refund" && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200 space-y-2">
              <p className="font-semibold">Simulated Financial Action Confirmation</p>
              <p>
                This will execute a sandbox refund of{" "}
                <strong>
                  {formatCurrency(activeApproval.proposed_amount_cents, activeApproval.currency)}
                </strong>{" "}
                for order <strong>{activeApproval.order_number}</strong>. No real money moves.
              </p>
              <label className="flex items-center gap-2 pt-1 cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmSandbox}
                  onChange={(e) => setConfirmSandbox(e.target.checked)}
                />
                <span>I confirm this sandbox refund action should execute exactly once.</span>
              </label>
            </div>
          )}
          <label className="block space-y-1 text-xs font-medium">
            Reviewer Note (optional)
            <Textarea
              rows={3}
              placeholder="Document why you approved this proposal..."
              value={approveNote}
              onChange={(e) => setApproveNote(e.target.value)}
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setApproveOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="success"
              loading={approveMutation.isPending}
              disabled={activeApproval?.action_type === "sandbox_refund" && !confirmSandbox}
              onClick={() => approveMutation.mutate()}
            >
              Approve &amp; Resume Graph
            </Button>
          </div>
        </div>
      </Modal>

      {/* Reject Modal */}
      <Modal
        open={rejectOpen}
        onClose={() => setRejectOpen(false)}
        title="Reject Proposal"
        description="Provide a reason. No sandbox action will execute."
      >
        <div className="space-y-4">
          <label className="block space-y-1 text-xs font-medium">
            Rejection Reason
            <Textarea
              rows={3}
              placeholder="e.g., Request requires additional warranty documentation..."
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              required
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setRejectOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={rejectMutation.isPending}
              disabled={rejectReason.trim().length < 3}
              onClick={() => rejectMutation.mutate()}
            >
              Confirm Rejection
            </Button>
          </div>
        </div>
      </Modal>

      {/* Revise Proposal Modal */}
      <Modal
        open={reviseOpen}
        onClose={() => setReviseOpen(false)}
        title="Revise Proposal"
        description="Creating a revision increments the version and invalidates the prior approval hash."
      >
        <div className="space-y-4">
          {activeApproval?.order_number && (
            <label className="block space-y-1 text-xs font-medium">
              Proposed Sandbox Amount ({activeApproval.currency})
              <Input
                type="number"
                step="0.01"
                min="0"
                value={reviseAmountDollars}
                onChange={(e) => setReviseAmountDollars(e.target.value)}
              />
            </label>
          )}
          <label className="block space-y-1 text-xs font-medium">
            Draft Customer Reply
            <Textarea
              rows={4}
              value={reviseReply}
              onChange={(e) => setReviseReply(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-xs font-medium">
            Revision Note (required)
            <Input
              placeholder="Why are you changing this proposal?"
              value={reviseNote}
              onChange={(e) => setReviseNote(e.target.value)}
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setReviseOpen(false)}>
              Cancel
            </Button>
            <Button
              loading={reviseMutation.isPending}
              disabled={reviseNote.trim().length < 3}
              onClick={() => reviseMutation.mutate()}
            >
              Save New Version
            </Button>
          </div>
        </div>
      </Modal>

      {/* Escalate Modal */}
      <Modal
        open={escalateOpen}
        onClose={() => setEscalateOpen(false)}
        title="Escalate to Human Specialist"
        description="Supersedes any pending proposal and routes the ticket out of automated resolution."
      >
        <div className="space-y-4">
          <label className="block space-y-1 text-xs font-medium">
            Escalation Reason
            <Textarea
              rows={3}
              value={escalateReason}
              onChange={(e) => setEscalateReason(e.target.value)}
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setEscalateOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={escalateMutation.isPending}
              onClick={() => escalateMutation.mutate()}
            >
              Escalate Ticket
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
