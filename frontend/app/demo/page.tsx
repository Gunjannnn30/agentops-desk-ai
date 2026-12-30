"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import {
  Inbox,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Activity,
  FileCheck2,
  Plus,
  ArrowRight,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import { Button, Card, EmptyState, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { formatCurrency, formatRelativeTime, humanizeLabel } from "@/lib/utils";

const CHART_COLORS = ["#6366f1", "#10b981", "#f59e0b", "#ef4444", "#0ea5e9", "#8b5cf6"];

export default function DashboardPage() {
  const [days, setDays] = useState(30);
  const router = useRouter();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard", days],
    queryFn: () => api.getDashboard(days),
  });

  const sampleMutation = useMutation({
    mutationFn: () =>
      api.createTicket({
        subject: "Sample refund request — wireless headphones (ORD-1001)",
        message:
          "Hi support, I would like to request a refund for my Noise-Canceling Wireless Headphones (ORD-1001). Delivered 9 days ago and unopened in box.",
        customer_name: "Maya Lin",
        customer_email: "maya.lin@example.com",
        order_number_ref: "ORD-1001",
        priority: "medium",
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({
        title: "Sample scenario loaded",
        description: `Created ${res.ticket.ticket_number}. Opening workspace...`,
        variant: "success",
      });
      router.push(`/demo/tickets/${res.ticket.id}`);
    },
    onError: (err: Error) => {
      toast({ title: "Could not load sample", description: err.message, variant: "error" });
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <div className="grid lg:grid-cols-2 gap-5">
          <Skeleton className="h-72" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm text-[var(--text-muted)]">Failed to load dashboard metrics.</p>
        <Button onClick={() => refetch()} className="mt-3">
          Retry
        </Button>
      </Card>
    );
  }

  const k = data.kpis;
  const kpiCards = [
    { label: "Total Tickets", value: k.total_tickets, icon: Inbox, tone: "text-indigo-500" },
    { label: "Open Tickets", value: k.open_tickets, icon: Activity, tone: "text-sky-500" },
    { label: "Awaiting Approval", value: k.awaiting_approval, icon: ShieldCheck, tone: "text-amber-500" },
    { label: "Resolved Tickets", value: k.resolved_tickets, icon: CheckCircle2, tone: "text-emerald-500" },
    { label: "Escalated", value: k.escalated_tickets, icon: AlertTriangle, tone: "text-orange-500" },
    {
      label: "Median Resolution",
      value: k.median_resolution_minutes !== null ? `${k.median_resolution_minutes}m` : "—",
      icon: Clock,
      tone: "text-[var(--text-subtle)]",
    },
    {
      label: "Approval Rate",
      value: k.approval_rate_pct !== null ? `${k.approval_rate_pct}%` : "—",
      icon: ShieldCheck,
      tone: "text-emerald-500",
    },
    {
      label: "Avg Agent Latency",
      value: k.avg_agent_latency_ms !== null ? `${k.avg_agent_latency_ms}ms` : "—",
      icon: Zap,
      tone: "text-indigo-500",
    },
    {
      label: "Est. AI Cost",
      value: k.estimated_cost_usd !== null ? `$${k.estimated_cost_usd.toFixed(4)}` : "Demo ($0)",
      icon: Activity,
      tone: "text-[var(--text-subtle)]",
    },
    {
      label: "Citation Coverage",
      value: k.policy_citation_coverage_pct !== null ? `${k.policy_citation_coverage_pct}%` : "—",
      icon: FileCheck2,
      tone: "text-emerald-500",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Support Operations Overview</h2>
          <p className="text-sm text-[var(--text-subtle)] mt-0.5">
            Real database-backed metrics from your isolated workspace{" "}
            <span className="inline-flex items-center rounded bg-[var(--surface-muted)] px-1.5 py-0.5 text-[10px] font-medium ml-1">
              Synthetic Data
            </span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Date range filter"
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-medium text-[var(--text)]"
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
          <Button
            variant="outline"
            size="sm"
            loading={sampleMutation.isPending}
            onClick={() => sampleMutation.mutate()}
          >
            <Zap className="h-3.5 w-3.5" />
            Load Sample Scenario
          </Button>
          <Link href="/demo/tickets?create=1">
            <Button size="sm">
              <Plus className="h-3.5 w-3.5" />
              New Ticket
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-2 md:grid-cols-5 gap-3.5">
        {kpiCards.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label} className="p-4">
              <div className="flex items-center justify-between">
                <p className="text-xs text-[var(--text-subtle)] font-medium truncate">{item.label}</p>
                <Icon className={`h-4 w-4 shrink-0 ${item.tone}`} />
              </div>
              <p className="text-2xl font-bold tracking-tight mt-2">{item.value}</p>
            </Card>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-3 gap-5">
        <Card className="p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold">Ticket Volume</h3>
            <span className="text-xs text-[var(--text-subtle)]">Last {days} days</span>
          </div>
          {data.ticket_volume.length === 0 ? (
            <EmptyState
              icon={<Inbox className="h-5 w-5" />}
              title="No ticket activity yet"
              description="Create a ticket or load a sample scenario to populate volume metrics."
            />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.ticket_volume}>
                  <defs>
                    <linearGradient id="ticketVolGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="date" tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="tickets"
                    stroke="#6366f1"
                    strokeWidth={2}
                    fill="url(#ticketVolGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Resolution Status</h3>
          {data.status_breakdown.length === 0 ? (
            <EmptyState
              icon={<CheckCircle2 className="h-5 w-5" />}
              title="No statuses"
              description="Run an investigation to see status distribution."
            />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.status_breakdown}
                    dataKey="count"
                    nameKey="status"
                    innerRadius={52}
                    outerRadius={80}
                    paddingAngle={3}
                  >
                    {data.status_breakdown.map((entry, idx) => (
                      <Cell key={entry.key} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
          <div className="flex flex-wrap gap-2 mt-2">
            {data.status_breakdown.map((s, idx) => (
              <span key={s.key} className="inline-flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ background: CHART_COLORS[idx % CHART_COLORS.length] }}
                />
                {s.status}: {s.count}
              </span>
            ))}
          </div>
        </Card>
      </div>

      {/* Category Distribution + Pending Approvals + Activity */}
      <div className="grid lg:grid-cols-3 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Category Distribution</h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.category_distribution} layout="vertical" margin={{ left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
                <XAxis type="number" allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="category"
                  width={110}
                  tick={{ fill: "var(--text-muted)", fontSize: 10 }}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="#6366f1" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Pending Approvals</h3>
            <Link
              href="/demo/approvals"
              className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
            >
              View all <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {data.pending_approvals.length === 0 ? (
            <EmptyState
              icon={<ShieldCheck className="h-5 w-5" />}
              title="Queue is clear"
              description="Investigate a ticket in the Inbox to generate a human approval request."
              action={
                <Link href="/demo/tickets">
                  <Button variant="outline" size="sm">
                    Open Ticket Inbox
                  </Button>
                </Link>
              }
            />
          ) : (
            <div className="space-y-2.5 flex-1">
              {data.pending_approvals.map((apr) => (
                <Link
                  key={apr.id}
                  href={`/demo/tickets/${apr.ticket_id}`}
                  className="block rounded-lg border border-[var(--border)] p-3 hover:border-indigo-500/40 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono font-medium text-[var(--text)]">
                      {apr.ticket_number}
                    </span>
                    <StatusBadge status={apr.risk_level === "high" ? "blocked" : "pending"} />
                  </div>
                  <p className="text-xs text-[var(--text-muted)] mt-1 truncate">
                    {humanizeLabel(apr.action_type)}
                    {apr.proposed_amount_cents
                      ? ` · ${formatCurrency(apr.proposed_amount_cents, apr.currency)}`
                      : ""}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-3">Recent Audit Activity</h3>
          {data.recent_activity.length === 0 ? (
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No activity yet"
              description="Actions and approvals will appear here chronologically."
            />
          ) : (
            <div className="space-y-3">
              {data.recent_activity.slice(0, 6).map((evt) => (
                <div key={evt.id} className="text-xs border-b border-[var(--border)] last:border-0 pb-2.5 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-[var(--text)] truncate">
                      {humanizeLabel(evt.action)}
                    </span>
                    <span className="text-[10px] text-[var(--text-subtle)] shrink-0">
                      {formatRelativeTime(evt.created_at)}
                    </span>
                  </div>
                  <p className="text-[var(--text-subtle)] mt-0.5 line-clamp-2">{evt.summary}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
