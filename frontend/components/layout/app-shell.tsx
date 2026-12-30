"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Inbox,
  ShieldCheck,
  BookOpen,
  Workflow,
  FlaskConical,
  BarChart3,
  Settings,
  Sun,
  Moon,
  Menu,
  X,
  RotateCcw,
  Sparkles,
  ExternalLink,
} from "lucide-react";
import { useTheme } from "@/components/providers";
import { useDemoSession } from "@/hooks/use-demo-session";
import { Button } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/demo", label: "Overview", icon: LayoutDashboard, exact: true },
  { href: "/demo/tickets", label: "Ticket Inbox", icon: Inbox },
  { href: "/demo/approvals", label: "Approvals", icon: ShieldCheck },
  { href: "/demo/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { href: "/demo/agent-runs", label: "Agent Runs", icon: Workflow },
  { href: "/demo/evaluation-lab", label: "Evaluation Lab", icon: FlaskConical },
  { href: "/demo/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/demo/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { theme, toggleTheme } = useTheme();
  const { session, isLoading, error, retry, resetDemo, isResetting } = useDemoSession();
  const [mobileOpen, setMobileOpen] = useState(false);

  const currentNav =
    NAV_ITEMS.find((n) => (n.exact ? pathname === n.href : pathname.startsWith(n.href))) ||
    NAV_ITEMS[0];

  const SidebarContent = (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 h-16 border-b border-[var(--border)]">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <Sparkles className="h-4 w-4" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold tracking-tight text-[var(--text)]">AgentOps Desk</p>
            <p className="text-[10px] font-medium text-[var(--text-subtle)] uppercase tracking-wider">
              AI Operations Console
            </p>
          </div>
        </Link>
        <button
          type="button"
          className="lg:hidden p-1.5 rounded-md text-[var(--text-subtle)] hover:bg-[var(--surface-muted)]"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1" aria-label="Main navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = item.exact
            ? pathname === item.href
            : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={cn(
                "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-indigo-600/12 text-indigo-600 dark:text-indigo-300 border border-indigo-500/20"
                  : "text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] border border-transparent"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="p-3 border-t border-[var(--border)] space-y-2.5">
        <div className="rounded-lg bg-[var(--surface-muted)] p-3 text-xs">
          <div className="flex items-center justify-between mb-1">
            <span className="font-semibold text-[var(--text)]">Sandbox Mode</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-700 dark:text-amber-300">
              Isolated
            </span>
          </div>
          <p className="text-[11px] text-[var(--text-subtle)] leading-relaxed">
            Simulated orders &amp; refunds only. Zero real payments or emails.
          </p>
          <button
            type="button"
            onClick={resetDemo}
            disabled={isResetting || !session}
            className="mt-2.5 inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface)] px-2.5 py-1.5 text-[11px] font-medium text-[var(--text)] hover:bg-[var(--surface-muted)] disabled:opacity-50 cursor-pointer"
          >
            <RotateCcw className={cn("h-3 w-3", isResetting && "animate-spin")} />
            Reset Demo Workspace
          </button>
        </div>
        <a
          href="https://github.com/Gunjannnn30/agentops-desk-ai"
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs text-[var(--text-subtle)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)]"
        >
          <span>GitHub Repository</span>
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[var(--bg)]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 bg-[var(--surface)] border-r border-[var(--border)] z-30">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-72 max-w-[85vw] bg-[var(--surface)] border-r border-[var(--border)] h-full shadow-2xl">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 bg-[var(--surface)]/85 backdrop-blur-md border-b border-[var(--border)] flex items-center justify-between px-4 sm:px-6 gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              className="lg:hidden p-2 rounded-lg text-[var(--text-muted)] hover:bg-[var(--surface-muted)]"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-base sm:text-lg font-semibold text-[var(--text)] truncate">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <span className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface-muted)] px-2.5 py-1 text-xs text-[var(--text-muted)]">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {session ? `Provider: ${session.ai_provider}` : "Connecting..."}
            </span>
            <span className="hidden sm:inline-flex items-center rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-xs font-medium text-indigo-700 dark:text-indigo-300">
              Demo Mode
            </span>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-[var(--border)]">
              <div className="h-8 w-8 rounded-full bg-indigo-600/15 text-indigo-600 dark:text-indigo-300 flex items-center justify-center text-xs font-semibold">
                GJ
              </div>
              <div className="hidden xl:block leading-tight">
                <p className="text-xs font-medium text-[var(--text)]">
                  {session?.display_name || "Reviewer"}
                </p>
                <p className="text-[10px] text-[var(--text-subtle)]">Support Manager</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto min-w-0">
          {isLoading ? (
            <div className="space-y-4 py-8">
              <div className="h-8 w-56 rounded-lg bg-[var(--surface-muted)] animate-pulse" />
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="h-28 rounded-xl bg-[var(--surface-muted)] animate-pulse" />
                ))}
              </div>
              <p className="text-xs text-[var(--text-subtle)]">
                Initializing your isolated AgentOps sandbox workspace...
              </p>
            </div>
          ) : error ? (
            <div className="surface-card p-8 text-center max-w-md mx-auto my-12">
              <h2 className="text-base font-semibold text-[var(--text)]">
                Unable to connect to AgentOps API
              </h2>
              <p className="text-sm text-[var(--text-subtle)] mt-2">{error.message}</p>
              <Button onClick={retry} className="mt-4">
                Retry connection
              </Button>
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}
