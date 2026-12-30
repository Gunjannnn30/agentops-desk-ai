"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { BarChart3 } from "lucide-react";
import { api } from "@/lib/api";
import { Card, EmptyState, Skeleton } from "@/components/ui/primitives";

export default function AnalyticsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["analytics"],
    queryFn: () => api.getAnalytics(),
  });

  if (isLoading) {
    return (
      <div className="grid lg:grid-cols-2 gap-5">
        {[1, 2, 3, 4].map((i) => (
          <Skeleton key={i} className="h-64" />
        ))}
      </div>
    );
  }

  if (!data) {
    return (
      <Card>
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" />}
          title="Analytics unavailable"
          description="Try refreshing after running an agent investigation."
        />
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Product Analytics</h2>
        <p className="text-sm text-[var(--text-subtle)] mt-0.5">
          Operational metrics derived directly from your sandbox workspace{" "}
          <span className="inline-flex items-center rounded bg-[var(--surface-muted)] px-1.5 py-0.5 text-[10px] font-medium ml-1">
            Synthetic Data
          </span>
        </p>
      </div>

      <div className="grid sm:grid-cols-3 gap-4">
        <Card className="p-4">
          <p className="text-xs text-[var(--text-subtle)]">Policy Retrieval Hit Rate</p>
          <p className="text-2xl font-bold mt-1.5">
            {data.policy_retrieval_stats.hit_rate_pct !== null
              ? `${data.policy_retrieval_stats.hit_rate_pct}%`
              : "—"}
          </p>
          <p className="text-[11px] text-[var(--text-subtle)] mt-1">
            {data.policy_retrieval_stats.hits} hits / {data.policy_retrieval_stats.total_queries} queries
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[var(--text-subtle)]">Resolved Tickets</p>
          <p className="text-2xl font-bold mt-1.5">{data.cost_summary.resolved_tickets}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[var(--text-subtle)]">Cost per Resolved Ticket</p>
          <p className="text-2xl font-bold mt-1.5">
            {data.cost_summary.cost_per_resolved_usd !== null
              ? `$${data.cost_summary.cost_per_resolved_usd.toFixed(4)}`
              : "N/A (Demo)"}
          </p>
          <p className="text-[11px] text-[var(--text-subtle)] mt-1">{data.cost_summary.note}</p>
        </Card>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Resolution Time Distribution</h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.resolution_time_buckets}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="bucket" tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Approval Outcomes</h3>
          {data.approval_outcomes.length === 0 ? (
            <EmptyState
              icon={<BarChart3 className="h-5 w-5" />}
              title="No decisions yet"
              description="Approve or reject a proposal to populate this chart."
            />
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.approval_outcomes}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="outcome" tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="count" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Most Common Issue Categories</h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.top_categories}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="category" tick={{ fill: "var(--text-subtle)", fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-4">Escalation &amp; Block Reasons</h3>
          {data.escalation_reasons.length === 0 ? (
            <EmptyState
              icon={<BarChart3 className="h-5 w-5" />}
              title="No escalations yet"
              description="Run the prompt-injection or missing-order scenario to see security blocks."
            />
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.escalation_reasons}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="reason" tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--text-subtle)", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
