"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Plus, Search, RefreshCw, Edit3, Power } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";
import type { PolicyDocument } from "@/lib/types";
import {
  Button,
  Card,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";
import { cn, formatRelativeTime, humanizeLabel } from "@/lib/utils";

export default function KnowledgeBasePage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<
    { title: string; section_title: string; version_number: number; excerpt: string; score: number }[]
  >([]);
  const [searching, setSearching] = useState(false);

  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState<PolicyDocument | null>(null);
  const [form, setForm] = useState({
    title: "",
    category: "refund_request",
    content: "",
    change_summary: "",
  });

  const { data: policies, isLoading } = useQuery({
    queryKey: ["policies"],
    queryFn: () => api.listPolicies(),
  });

  const saveMut = useMutation({
    mutationFn: () =>
      editing
        ? api.updatePolicy(editing.id, {
            title: form.title,
            category: form.category,
            content: form.content,
            change_summary: form.change_summary || "Updated policy content",
          })
        : api.createPolicy({
            title: form.title,
            category: form.category,
            content: form.content,
            change_summary: form.change_summary || "Initial policy publication",
          }),
    onSuccess: (doc) => {
      queryClient.invalidateQueries({ queryKey: ["policies"] });
      setEditorOpen(false);
      toast({
        title: editing ? `Policy updated to v${doc.current_version_number}` : "Policy created",
        description: "Stale approvals referencing prior versions will require revalidation.",
        variant: "success",
      });
    },
    onError: (err: Error) => toast({ title: "Save failed", description: err.message, variant: "error" }),
  });

  const toggleMut = useMutation({
    mutationFn: (doc: PolicyDocument) => api.updatePolicy(doc.id, { is_active: !doc.is_active }),
    onSuccess: (doc) => {
      queryClient.invalidateQueries({ queryKey: ["policies"] });
      toast({
        title: `${doc.title} ${doc.is_active ? "activated" : "deactivated"}`,
        variant: "info",
      });
    },
  });

  const reindexMut = useMutation({
    mutationFn: (id: string) => api.reindexPolicy(id),
    onSuccess: (doc) => {
      queryClient.invalidateQueries({ queryKey: ["policies"] });
      toast({
        title: `Reindexed ${doc.title}`,
        description: `${doc.chunk_count} searchable sections indexed.`,
        variant: "success",
      });
    },
  });

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim().length < 2) return;
    setSearching(true);
    try {
      const hits = await api.searchPolicies(searchQuery.trim());
      setSearchHits(hits);
    } catch (err) {
      toast({
        title: "Search failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setSearching(false);
    }
  };

  const openCreate = () => {
    setEditing(null);
    setForm({
      title: "",
      category: "refund_request",
      content: "## Rule Summary\nDescribe eligibility windows and approval rules here.",
      change_summary: "",
    });
    setEditorOpen(true);
  };

  const openEdit = (doc: PolicyDocument) => {
    setEditing(doc);
    setForm({
      title: doc.title,
      category: doc.category,
      content: doc.content,
      change_summary: "",
    });
    setEditorOpen(true);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Policy Knowledge Base</h2>
          <p className="text-sm text-[var(--text-subtle)] mt-0.5">
            Versioned policies indexed into searchable sections. Edits increment versions and prevent silent drift.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" /> New Policy
        </Button>
      </div>

      {/* Live Retrieval Tester */}
      <Card className="p-4 space-y-3">
        <form onSubmit={runSearch} className="flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-[var(--text-subtle)] absolute left-3 top-2.5" />
            <Input
              className="pl-9"
              placeholder="Test policy retrieval (e.g., damaged monitor 45 days, prompt injection, duplicate charge)..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary" loading={searching}>
            Search Matches
          </Button>
        </form>
        {searchHits.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-[var(--border)]">
            <p className="text-xs font-semibold text-[var(--text-subtle)]">
              Top {searchHits.length} Retrieval Matches
            </p>
            {searchHits.map((h, i) => (
              <div key={i} className="rounded-lg bg-[var(--surface-muted)] p-3 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">
                    {h.title} · {h.section_title}
                  </span>
                  <span className="font-mono text-[10px] text-indigo-600 dark:text-indigo-300">
                    v{h.version_number} · score {h.score}
                  </span>
                </div>
                <p className="text-[var(--text-muted)]">{h.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Policy Grid */}
      {isLoading ? (
        <div className="grid md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-48" />
          ))}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {policies?.map((doc) => (
            <Card key={doc.id} className={cn("p-5 space-y-3", !doc.is_active && "opacity-65")}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <BookOpen className="h-4 w-4 text-indigo-500" />
                    <h3 className="text-sm font-semibold">{doc.title}</h3>
                  </div>
                  <p className="text-xs text-[var(--text-subtle)] mt-1 font-mono">
                    {doc.slug} · v{doc.current_version_number} · {doc.chunk_count} sections
                  </p>
                </div>
                <span
                  className={cn(
                    "rounded-full px-2.5 py-0.5 text-[10px] font-medium border",
                    doc.is_active
                      ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30"
                      : "bg-slate-500/10 text-slate-500 border-slate-500/30"
                  )}
                >
                  {doc.is_active ? "Active" : "Inactive"}
                </span>
              </div>
              <p className="text-xs text-[var(--text-muted)] line-clamp-4 whitespace-pre-wrap leading-relaxed">
                {doc.content}
              </p>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--border)] text-xs">
                <span className="text-[var(--text-subtle)]">
                  {humanizeLabel(doc.category)} · Updated {formatRelativeTime(doc.updated_at)}
                </span>
                <div className="flex items-center gap-1.5">
                  <Button variant="ghost" size="sm" onClick={() => openEdit(doc)}>
                    <Edit3 className="h-3.5 w-3.5" /> Edit
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => reindexMut.mutate(doc.id)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Reindex
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => toggleMut.mutate(doc)}>
                    <Power className="h-3.5 w-3.5" /> {doc.is_active ? "Disable" : "Enable"}
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        title={editing ? `Edit Policy (creates v${editing.current_version_number + 1})` : "Create Policy Document"}
        description="Use ## Section Headings so retrieval indexes each policy rule cleanly."
        maxWidth="max-w-xl"
      >
        <div className="space-y-4">
          <label className="block space-y-1 text-xs font-medium">
            Title
            <Input
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g., Holiday Extended Return Policy"
            />
          </label>
          <label className="block space-y-1 text-xs font-medium">
            Category
            <Select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
            >
              <option value="refund_request">Refund Request</option>
              <option value="damaged_item">Damaged Item</option>
              <option value="late_delivery">Late Delivery</option>
              <option value="duplicate_charge">Duplicate Charge</option>
              <option value="subscription_cancellation">Subscription Cancellation</option>
              <option value="security_risk">Security &amp; Escalation</option>
            </Select>
          </label>
          <label className="block space-y-1 text-xs font-medium">
            Policy Content (Markdown sections)
            <Textarea
              rows={8}
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
            />
          </label>
          <label className="block space-y-1 text-xs font-medium">
            Change Summary
            <Input
              value={form.change_summary}
              onChange={(e) => setForm({ ...form, change_summary: e.target.value })}
              placeholder="Why was this version updated?"
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setEditorOpen(false)}>
              Cancel
            </Button>
            <Button
              loading={saveMut.isPending}
              disabled={form.title.trim().length < 3 || form.content.trim().length < 20}
              onClick={() => saveMut.mutate()}
            >
              {editing ? "Save New Version" : "Publish Policy"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
