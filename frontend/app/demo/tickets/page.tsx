"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Search,
  Plus,
  ShieldAlert,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Inbox,
} from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { cn, formatRelativeTime, humanizeLabel, PRIORITY_STYLES } from "@/lib/utils";

function TicketsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [priority, setPriority] = useState("all");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);

  const [form, setForm] = useState({
    subject: "",
    message: "",
    customer_name: "Jordan Lee",
    customer_email: "jordan.lee@example.com",
    order_number_ref: "ORD-1001",
    priority: "medium",
  });
  const [formError, setFormError] = useState("");

  useEffect(() => {
    if (searchParams.get("create") === "1") setCreateOpen(true);
  }, [searchParams]);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["tickets", search, status, category, priority, sort, page],
    queryFn: () =>
      api.listTickets({ search, status, category, priority, sort, page, page_size: 12 }),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      api.createTicket({
        ...form,
        order_number_ref: form.order_number_ref.trim() || undefined,
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setCreateOpen(false);
      setFormError("");
      setForm({
        subject: "",
        message: "",
        customer_name: "Jordan Lee",
        customer_email: "jordan.lee@example.com",
        order_number_ref: "ORD-1001",
        priority: "medium",
      });
      toast({
        title: `Ticket ${res.ticket.ticket_number} created`,
        description: "Redirecting to agent investigation workspace.",
        variant: "success",
      });
      router.push(`/demo/tickets/${res.ticket.id}`);
    },
    onError: (err: Error) => setFormError(err.message),
  });

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (form.subject.trim().length < 4) {
      setFormError("Subject must be at least 4 characters.");
      return;
    }
    if (form.message.trim().length < 10) {
      setFormError("Customer message must be at least 10 characters.");
      return;
    }
    setFormError("");
    createMutation.mutate();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Ticket Inbox</h2>
          <p className="text-sm text-[var(--text-subtle)] mt-0.5">
            Select any scenario ticket to run the LangGraph investigation workflow.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          Create Ticket
        </Button>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="h-4 w-4 text-[var(--text-subtle)] absolute left-3 top-2.5" />
            <Input
              placeholder="Search ticket ID, customer, subject, ORD-..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
              aria-label="Search tickets"
            />
          </div>
          <Select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All statuses</option>
            <option value="new">New</option>
            <option value="investigating">Investigating</option>
            <option value="awaiting_approval">Awaiting Approval</option>
            <option value="resolved">Resolved</option>
            <option value="rejected">Rejected</option>
            <option value="escalated">Escalated</option>
            <option value="failed">Failed</option>
          </Select>
          <Select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All categories</option>
            <option value="refund_request">Refund Request</option>
            <option value="damaged_item">Damaged Item</option>
            <option value="late_delivery">Late Delivery</option>
            <option value="duplicate_charge">Duplicate Charge</option>
            <option value="subscription_cancellation">Subscription</option>
            <option value="missing_order_info">Missing Order</option>
            <option value="security_risk">Security Risk</option>
          </Select>
          <Select
            aria-label="Sort tickets"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="newest">Sort: Newest</option>
            <option value="oldest">Sort: Oldest</option>
            <option value="priority">Sort: Security &amp; Urgency</option>
          </Select>
        </div>
        <div className="flex items-center gap-2 mt-3 flex-wrap">
          <span className="text-xs text-[var(--text-subtle)]">Priority:</span>
          {["all", "urgent", "high", "medium", "low"].map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => {
                setPriority(p);
                setPage(1);
              }}
              className={cn(
                "rounded-full px-2.5 py-0.5 text-xs font-medium border transition-colors cursor-pointer",
                priority === p
                  ? "bg-indigo-600 text-white border-indigo-600"
                  : "border-[var(--border)] text-[var(--text-muted)] hover:bg-[var(--surface-muted)]"
              )}
            >
              {humanizeLabel(p)}
            </button>
          ))}
        </div>
      </Card>

      {/* Ticket List */}
      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="p-5 space-y-3">
            {[1, 2, 3, 4, 5].map((i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : error ? (
          <div className="p-10 text-center">
            <p className="text-sm text-red-500">Failed to load tickets.</p>
            <Button variant="outline" size="sm" onClick={() => refetch()} className="mt-3">
              Retry
            </Button>
          </div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            icon={<Inbox className="h-5 w-5" />}
            title="No matching tickets"
            description="Adjust your search or filters, or create a new synthetic support ticket."
            action={
              <Button variant="outline" size="sm" onClick={() => setCreateOpen(true)}>
                Create Ticket
              </Button>
            }
          />
        ) : (
          <>
            {/* Desktop Table */}
            <div className="hidden lg:block overflow-x-auto">
              <table className="w-full text-sm table-auto">
                <thead className="bg-[var(--surface-muted)]/60 border-b border-[var(--border)] text-[11px] text-[var(--text-subtle)] uppercase tracking-wider">
                  <tr>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Ticket</th>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Customer</th>
                    <th className="text-left px-3 py-3 font-medium">Subject</th>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Category</th>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Priority</th>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Status</th>
                    <th className="text-left px-3 py-3 font-medium whitespace-nowrap">Created</th>
                    <th className="text-right px-3 py-3 font-medium whitespace-nowrap">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {data.items.map((t) => (
                    <tr
                      key={t.id}
                      onClick={() => router.push(`/demo/tickets/${t.id}`)}
                      className="hover:bg-[var(--surface-muted)]/40 cursor-pointer transition-colors"
                    >
                      <td className="px-3 py-3 font-mono text-xs font-medium whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          {t.ticket_number}
                          {t.security_flagged && (
                            <ShieldAlert
                              className="h-3.5 w-3.5 text-red-500"
                              aria-label="Prompt injection flagged"
                            />
                          )}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-xs whitespace-nowrap">
                        <p className="font-medium text-[var(--text)]">{t.customer_name}</p>
                        <p className="text-[var(--text-subtle)] font-mono text-[11px]">
                          {t.order_number_ref || "No order ref"}
                        </p>
                      </td>
                      <td className="px-3 py-3 max-w-[220px] xl:max-w-xs truncate font-medium text-xs text-[var(--text)]">
                        {t.subject}
                      </td>
                      <td className="px-3 py-3 text-xs text-[var(--text-muted)] whitespace-nowrap">
                        {humanizeLabel(t.category)}
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <span
                          className={cn(
                            "rounded-md px-2 py-0.5 text-[11px] font-medium",
                            PRIORITY_STYLES[t.priority] || PRIORITY_STYLES.medium
                          )}
                        >
                          {humanizeLabel(t.priority)}
                        </span>
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <StatusBadge status={t.status} />
                      </td>
                      <td className="px-3 py-3 text-xs text-[var(--text-subtle)] whitespace-nowrap">
                        {formatRelativeTime(t.created_at)}
                      </td>
                      <td className="px-3 py-3 text-right whitespace-nowrap">
                        <Link
                          href={`/demo/tickets/${t.id}`}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                        >
                          Open <ArrowRight className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile / Tablet Cards */}
            <div className="lg:hidden divide-y divide-[var(--border)]">
              {data.items.map((t) => (
                <Link
                  key={t.id}
                  href={`/demo/tickets/${t.id}`}
                  className="block p-4 hover:bg-[var(--surface-muted)]/40 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-medium flex items-center gap-1.5">
                      {t.ticket_number}
                      {t.security_flagged && <ShieldAlert className="h-3.5 w-3.5 text-red-500" />}
                    </span>
                    <StatusBadge status={t.status} />
                  </div>
                  <p className="text-sm font-medium text-[var(--text)] leading-snug">{t.subject}</p>
                  <div className="flex items-center justify-between text-xs text-[var(--text-subtle)]">
                    <span>{t.customer_name} · {humanizeLabel(t.category)}</span>
                    <span>{formatRelativeTime(t.created_at)}</span>
                  </div>
                </Link>
              ))}
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between px-4 py-3 border-t border-[var(--border)] text-xs text-[var(--text-subtle)]">
              <span>
                Showing {data.items.length} of {data.total} tickets
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  <ChevronLeft className="h-3.5 w-3.5" /> Prev
                </Button>
                <span className="font-mono">
                  {data.page}/{data.total_pages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next <ChevronRight className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      {/* Create Ticket Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Support Ticket"
        description="Use fictional details only. Existing seeded order IDs: ORD-1001, ORD-1002, ORD-1003, ORD-1005, ORD-1006, ORD-1007."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-300">
              {formError}
            </div>
          )}
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="space-y-1 text-xs font-medium">
              Customer Name
              <Input
                value={form.customer_name}
                onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                required
              />
            </label>
            <label className="space-y-1 text-xs font-medium">
              Customer Email
              <Input
                type="email"
                value={form.customer_email}
                onChange={(e) => setForm({ ...form, customer_email: e.target.value })}
                required
              />
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="space-y-1 text-xs font-medium">
              Order Reference (optional)
              <Input
                placeholder="ORD-1001"
                value={form.order_number_ref}
                onChange={(e) => setForm({ ...form, order_number_ref: e.target.value })}
              />
            </label>
            <label className="space-y-1 text-xs font-medium">
              Priority
              <Select
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: e.target.value })}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </Select>
            </label>
          </div>
          <label className="block space-y-1 text-xs font-medium">
            Subject
            <Input
              placeholder="e.g., Refund request for ORD-1001"
              value={form.subject}
              onChange={(e) => setForm({ ...form, subject: e.target.value })}
              required
            />
          </label>
          <label className="block space-y-1 text-xs font-medium">
            Customer Message
            <Textarea
              rows={4}
              placeholder="Describe the refund request, damaged product, or test a prompt-injection phrase..."
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              required
            />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={createMutation.isPending}>
              Create &amp; Open Ticket
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export default function TicketsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96" />}>
      <TicketsContent />
    </Suspense>
  );
}
