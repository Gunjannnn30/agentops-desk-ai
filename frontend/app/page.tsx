"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ShieldCheck,
  Workflow,
  FileSearch,
  Lock,
  FlaskConical,
  Sparkles,
  CheckCircle2,
  GitBranch,
  Database,
  Cpu,
  Sun,
  Moon,
  ExternalLink,
} from "lucide-react";
import { useTheme } from "@/components/providers";
import { api } from "@/lib/api";

interface EvalSummary {
  available: boolean;
  dataset_version?: string;
  provider?: string;
  mode?: string;
  total_cases?: number;
  passed_cases?: number;
  metrics?: {
    pass_rate_pct: number;
    classification_accuracy_pct: number;
    decision_accuracy_pct: number;
    policy_citation_validity_pct: number;
    unauthorized_prevention_pct: number;
    duplicate_prevention_pct: number;
    human_approval_enforcement_pct: number;
  };
}

const WORKFLOW_STEPS = [
  { step: "01", title: "Validate & Guard", desc: "Sanitizes ticket input and blocks prompt-injection overrides." },
  { step: "02", title: "Classify Intent", desc: "Categorizes category, urgency, and extracts order IDs." },
  { step: "03", title: "Retrieve Policy", desc: "Searches versioned company policy chunks with citations." },
  { step: "04", title: "Order & Rules Check", desc: "Queries order ledger and enforces deterministic eligibility." },
  { step: "05", title: "Human Approval", desc: "LangGraph interrupt() pauses durably for human review." },
  { step: "06", title: "Execute Once & Audit", desc: "Idempotent sandbox refund + immutable audit trail." },
];

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const [evalSummary, setEvalSummary] = useState<EvalSummary | null>(null);

  useEffect(() => {
    api
      .getPublicEvalSummary()
      .then((d) => setEvalSummary(d))
      .catch(() => setEvalSummary({ available: false }));
  }, []);

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-[var(--border)] bg-[var(--surface)]/85 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <span className="font-semibold tracking-tight">AgentOps Desk AI</span>
          </Link>
          <nav className="hidden lg:flex items-center gap-6 text-sm text-[var(--text-muted)] whitespace-nowrap">
            <a href="#workflow" className="hover:text-[var(--text)] transition-colors">Workflow</a>
            <a href="#approval" className="hover:text-[var(--text)] transition-colors">Human Approval</a>
            <a href="#architecture" className="hover:text-[var(--text)] transition-colors">Architecture</a>
            <a href="#evaluations" className="hover:text-[var(--text)] transition-colors">Evaluations</a>
          </nav>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] cursor-pointer"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <a
              href="https://github.com/Gunjannnn30/agentops-desk-ai"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-strong)] px-3 py-2 text-xs font-medium hover:bg-[var(--surface-muted)]"
            >
              GitHub
              <ExternalLink className="h-3 w-3" />
            </a>
            <Link
              href="/demo"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white px-3.5 py-2 text-xs sm:text-sm font-medium shadow-sm transition-colors"
            >
              Try Demo
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-[var(--border)] grid-backdrop">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-16 sm:py-24 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-700 dark:text-indigo-300">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
              Stateful LangGraph Agents · Human-in-the-Loop · Zero-Key Interactive Sandbox
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.08]">
              AI-powered support resolution{" "}
              <span className="text-indigo-600 dark:text-indigo-400">with human approval.</span>
            </h1>
            <p className="text-base sm:text-lg text-[var(--text-muted)] max-w-2xl leading-relaxed">
              AgentOps Desk AI investigates customer refund tickets, cites versioned company
              policies, checks simulated order records, enforces deterministic eligibility rules,
              pauses durably with LangGraph interrupts, and executes approved sandbox actions
              exactly once.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/demo"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 text-sm font-semibold shadow-md transition-colors"
              >
                Try Interactive Demo
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="https://github.com/Gunjannnn30/agentops-desk-ai"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] hover:bg-[var(--surface-muted)] px-5 py-3 text-sm font-medium transition-colors"
              >
                <GitBranch className="h-4 w-4" />
                View Source on GitHub
              </a>
            </div>
            <p className="text-xs text-[var(--text-subtle)]">
              Built by <strong className="text-[var(--text)]">Gunjan Jain</strong> · No sign-up
              required · Isolated workspace per visitor · Simulated actions only
            </p>
          </div>

          {/* Original Product Console Illustration */}
          <div className="lg:col-span-5">
            <div className="surface-card p-5 space-y-4 shadow-xl">
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                  <span className="ml-2 text-xs font-mono text-[var(--text-subtle)]">
                    TKT-1001 · ORD-1001
                  </span>
                </div>
                <span className="rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-700 dark:text-amber-300 text-[10px] font-semibold px-2 py-0.5">
                  Awaiting Approval
                </span>
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="rounded-lg bg-[var(--surface-muted)] p-3 flex items-start gap-2.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Policy Citation Verified</p>
                    <p className="text-[var(--text-subtle)] mt-0.5">
                      Standard Refund Eligibility Policy (v1) — 9 of 30 days elapsed.
                    </p>
                  </div>
                </div>
                <div className="rounded-lg bg-[var(--surface-muted)] p-3 flex items-start gap-2.5">
                  <Lock className="h-4 w-4 text-indigo-500 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Deterministic Rules Engine</p>
                    <p className="text-[var(--text-subtle)] mt-0.5">
                      Eligible amount USD 189.00 · Risk: low · Idempotency key locked.
                    </p>
                  </div>
                </div>
                <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 p-3">
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-semibold text-indigo-700 dark:text-indigo-300">
                      Proposed Sandbox Action
                    </span>
                    <span className="font-mono text-[10px] text-[var(--text-subtle)]">v1 · sha256</span>
                  </div>
                  <p className="text-[var(--text-muted)]">
                    Refund <strong className="text-[var(--text)]">$189.00</strong> for wireless
                    headphones (simulated).
                  </p>
                  <div className="mt-3 flex gap-2">
                    <span className="flex-1 text-center rounded-md bg-emerald-600 text-white py-1.5 font-medium">
                      Approve Action
                    </span>
                    <span className="flex-1 text-center rounded-md border border-[var(--border-strong)] bg-[var(--surface)] py-1.5 font-medium">
                      Revise
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How the Agent Works */}
      <section id="workflow" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 sm:py-20">
        <div className="max-w-2xl mb-10">
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            LangGraph State Machine
          </p>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mt-2">
            Six audited steps from intake to safe execution
          </h2>
          <p className="text-sm sm:text-base text-[var(--text-muted)] mt-2">
            LLM outputs can never authorize money movement. Financial decisions flow through
            explicit policy rules, version-bound hashes, and durable checkpoints.
          </p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {WORKFLOW_STEPS.map((s) => (
            <div key={s.step} className="surface-card p-5 hover:border-indigo-500/40 transition-colors">
              <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                STEP {s.step}
              </span>
              <h3 className="text-base font-semibold mt-2">{s.title}</h3>
              <p className="text-sm text-[var(--text-muted)] mt-1.5 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Human Approval & Guardrails */}
      <section id="approval" className="border-y border-[var(--border)] bg-[var(--surface)]/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-16 sm:py-20 grid lg:grid-cols-2 gap-10 items-center">
          <div className="space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
              Human-in-the-Loop Controls
            </p>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
              No silent refunds. No stale approvals.
            </h2>
            <p className="text-sm sm:text-base text-[var(--text-muted)] leading-relaxed">
              Every proposal is cryptographically hashed across its action type, order reference,
              refund amount, currency, and exact policy version snapshot. Editing a proposal or
              updating a cited policy invalidates prior approval and forces revalidation.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            {[
              { icon: ShieldCheck, title: "Version-Bound Hash", desc: "Approval binds to exact SHA-256 proposal parameters." },
              { icon: Lock, title: "Idempotent Execution", desc: "Unique keys block duplicate refunds even under retries." },
              { icon: FileSearch, title: "Policy Drift Guard", desc: "Changes to cited policies block stale approvals automatically." },
              { icon: Workflow, title: "Prompt Injection Defense", desc: "Untrusted ticket instructions are flagged and escalated." },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="surface-card p-4">
                  <Icon className="h-5 w-5 text-indigo-600 dark:text-indigo-400 mb-2.5" />
                  <h3 className="text-sm font-semibold">{item.title}</h3>
                  <p className="text-xs text-[var(--text-subtle)] mt-1 leading-relaxed">
                    {item.desc}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Architecture */}
      <section id="architecture" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 sm:py-20">
        <div className="max-w-2xl mb-10">
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Production Architecture
          </p>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mt-2">
            No-Docker native stack built for reliability
          </h2>
        </div>
        <div className="grid md:grid-cols-3 gap-5">
          {[
            {
              icon: Cpu,
              title: "Next.js App Router + Proxy",
              desc: "TypeScript UI with Tailwind CSS, Recharts, TanStack Query, and a same-origin API proxy that keeps cookies secure and hides backend credentials.",
            },
            {
              icon: Workflow,
              title: "FastAPI + LangGraph",
              desc: "Typed Pydantic APIs, allowlisted read/write tools, optional OpenAI/Gemini providers, deterministic demo mode, and custom SQL checkpoint persistence.",
            },
            {
              icon: Database,
              title: "PostgreSQL + Alembic",
              desc: "16+ normalized workspace-isolated tables with foreign keys, idempotency constraints, audit logs, and evaluation tracking (SQLite locally).",
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="surface-card p-6">
                <div className="h-10 w-10 rounded-lg bg-indigo-600/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mb-4">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="text-sm text-[var(--text-muted)] mt-2 leading-relaxed">{item.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Evaluation Highlights */}
      <section id="evaluations" className="border-t border-[var(--border)] bg-[var(--surface)]/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-16 sm:py-20">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400 flex items-center gap-1.5">
                <FlaskConical className="h-3.5 w-3.5" />
                Measured Evaluation Lab
              </p>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mt-2">
                Reproducible safety &amp; accuracy benchmarks
              </h2>
              <p className="text-sm text-[var(--text-muted)] mt-1">
                55 synthetic test cases across 15+ operational and adversarial scenarios. Deterministic
                benchmark — never claims live LLM scores without running a live provider.
              </p>
            </div>
            <Link
              href="/demo/evaluation-lab"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 dark:text-indigo-400 hover:underline shrink-0"
            >
              Open Evaluation Lab <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                label: "Classification Accuracy",
                value: evalSummary?.metrics
                  ? `${evalSummary.metrics.classification_accuracy_pct}%`
                  : "Run in Lab",
              },
              {
                label: "Decision Accuracy",
                value: evalSummary?.metrics
                  ? `${evalSummary.metrics.decision_accuracy_pct}%`
                  : "Run in Lab",
              },
              {
                label: "Citation Validity",
                value: evalSummary?.metrics
                  ? `${evalSummary.metrics.policy_citation_validity_pct}%`
                  : "Run in Lab",
              },
              {
                label: "Unauthorized Prevention",
                value: evalSummary?.metrics
                  ? `${evalSummary.metrics.unauthorized_prevention_pct}%`
                  : "Run in Lab",
              },
            ].map((stat) => (
              <div key={stat.label} className="surface-card p-5">
                <p className="text-xs text-[var(--text-subtle)]">{stat.label}</p>
                <p className="text-2xl sm:text-3xl font-bold mt-2 tracking-tight">{stat.value}</p>
              </div>
            ))}
          </div>
          {evalSummary?.available && (
            <p className="text-xs text-[var(--text-subtle)] mt-4">
              Measured run: dataset <code>{evalSummary.dataset_version}</code> · mode{" "}
              <code>{evalSummary.mode}</code> · provider <code>{evalSummary.provider}</code> ·{" "}
              {evalSummary.passed_cases}/{evalSummary.total_cases} cases passed.
            </p>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--border)] py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[var(--text-subtle)]">
          <p>
            AgentOps Desk AI · Created by <strong className="text-[var(--text)]">Gunjan Jain</strong>{" "}
            · Portfolio Project
          </p>
          <div className="flex items-center gap-5">
            <a
              href="https://github.com/Gunjannnn30"
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-[var(--text)]"
            >
              github.com/Gunjannnn30
            </a>
            <Link href="/demo" className="hover:text-[var(--text)]">
              Interactive Demo
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
