"use client";

import React from "react";
import { RotateCcw, Shield, Cpu, Database } from "lucide-react";
import { useDemoSession } from "@/hooks/use-demo-session";
import { Button, Card } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/utils";

export default function SettingsPage() {
  const { session, resetDemo, isResetting } = useDemoSession();

  return (
    <div className="space-y-5 max-w-3xl">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Workspace Settings</h2>
        <p className="text-sm text-[var(--text-subtle)] mt-0.5">
          Isolated session metadata, AI provider status, and active security controls.
        </p>
      </div>

      <Card className="p-5 space-y-3">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Database className="h-4 w-4 text-indigo-500" />
          Isolated Demo Workspace
        </h3>
        <div className="grid sm:grid-cols-2 gap-3 text-xs">
          <div>
            <p className="text-[var(--text-subtle)]">Workspace ID</p>
            <p className="font-mono mt-0.5">{session?.workspace_id}</p>
          </div>
          <div>
            <p className="text-[var(--text-subtle)]">Session Role</p>
            <p className="mt-0.5 font-medium">{session?.role}</p>
          </div>
          <div>
            <p className="text-[var(--text-subtle)]">Expires At</p>
            <p className="mt-0.5">{formatDateTime(session?.expires_at)}</p>
          </div>
          <div>
            <p className="text-[var(--text-subtle)]">Data Isolation</p>
            <p className="mt-0.5 font-medium text-emerald-600 dark:text-emerald-400">
              Scoped strictly to your signed HttpOnly cookie
            </p>
          </div>
        </div>
        <div className="pt-3 border-t border-[var(--border)]">
          <Button variant="outline" size="sm" loading={isResetting} onClick={resetDemo}>
            <RotateCcw className="h-3.5 w-3.5" /> Reset Demo Data
          </Button>
        </div>
      </Card>

      <Card className="p-5 space-y-2.5 text-xs">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Cpu className="h-4 w-4 text-indigo-500" />
          AI Provider Configuration
        </h3>
        <p className="text-[var(--text-muted)]">
          Active provider: <strong className="text-[var(--text)]">{session?.ai_provider}</strong>{" "}
          ({session?.ai_model || "deterministic-rules-v1"}).
        </p>
        <p className="text-[var(--text-subtle)] leading-relaxed">
          Public demo runs in zero-key deterministic mode so visitors never trigger unbounded API
          charges. Switch <code>AI_PROVIDER</code> to <code>openai</code> or <code>gemini</code> in
          backend environment variables to enable live LLM synthesis while keeping deterministic
          financial eligibility rules locked.
        </p>
      </Card>

      <Card className="p-5 space-y-2.5 text-xs">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Shield className="h-4 w-4 text-emerald-500" />
          Active Security Guardrails
        </h3>
        <ul className="space-y-1.5 text-[var(--text-muted)] list-disc pl-4">
          <li>HttpOnly signed session cookies with SameSite=Lax and CSRF double-submit header validation.</li>
          <li>Deterministic policy eligibility engine — LLM output alone cannot authorize a refund.</li>
          <li>SHA-256 proposal hash &amp; policy version drift detection prior to execution.</li>
          <li>Workspace-scoped idempotency keys preventing duplicate sandbox refunds.</li>
          <li>Prompt-injection scanner flagging untrusted instruction overrides in ticket messages.</li>
          <li>Allowlisted read/write tool registry blocking arbitrary SQL or shell execution.</li>
        </ul>
      </Card>
    </div>
  );
}
