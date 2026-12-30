import type {
  AgentRun,
  AgentRunDetail,
  AnalyticsData,
  ApprovalRequest,
  DashboardData,
  DemoSession,
  EvaluationOverview,
  EvaluationRunSummary,
  PolicyDocument,
  PolicyReference,
  TicketDetail,
  TicketListResponse,
} from "./types";

const PROXY_BASE = "/api/proxy";

let cachedCsrfToken: string | null = null;

export function setCsrfToken(token: string | null) {
  cachedCsrfToken = token;
}

function readCsrfFromCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|;\s*)agentops_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = cachedCsrfToken || readCsrfFromCookie();
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  const resp = await fetch(`${PROXY_BASE}${path}`, {
    ...init,
    method,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const errBody = await resp.json();
      msg = typeof errBody.detail === "string" ? errBody.detail : errBody.error || msg;
    } catch {
      // keep default message
    }
    throw new ApiError(msg, resp.status);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  startDemoSession: async (): Promise<DemoSession> => {
    const data = await request<DemoSession>("/api/v1/demo/session", { method: "POST" });
    setCsrfToken(data.csrf_token);
    return data;
  },
  resetDemo: () => request<{ status: string }>("/api/v1/demo/reset", { method: "POST" }),
  getDashboard: (days = 30) => request<DashboardData>(`/api/v1/dashboard?days=${days}`),
  getAnalytics: () => request<AnalyticsData>("/api/v1/analytics"),
  listTickets: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== "all") sp.set(k, String(v));
    });
    const qs = sp.toString();
    return request<TicketListResponse>(`/api/v1/tickets${qs ? `?${qs}` : ""}`);
  },
  getTicket: (id: string) => request<TicketDetail>(`/api/v1/tickets/${id}`),
  createTicket: (payload: {
    subject: string;
    message: string;
    customer_name: string;
    customer_email: string;
    order_number_ref?: string;
    priority: string;
  }) =>
    request<TicketDetail>("/api/v1/tickets", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  investigateTicket: (ticketId: string) =>
    request<AgentRunDetail>(`/api/v1/tickets/${ticketId}/investigate`, { method: "POST" }),
  escalateTicket: (ticketId: string, reason: string) =>
    request<TicketDetail>(`/api/v1/tickets/${ticketId}/escalate`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  listApprovals: (status?: string) =>
    request<ApprovalRequest[]>(
      `/api/v1/approvals${status && status !== "all" ? `?status=${status}` : ""}`
    ),
  approveProposal: (
    id: string,
    payload: {
      proposal_version: number;
      proposal_hash: string;
      reviewer_note?: string;
      confirm_sandbox_action: boolean;
    }
  ) =>
    request<ApprovalRequest>(`/api/v1/approvals/${id}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  rejectProposal: (id: string, payload: { proposal_version: number; reason: string }) =>
    request<ApprovalRequest>(`/api/v1/approvals/${id}/reject`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reviseProposal: (
    id: string,
    payload: {
      proposal_version: number;
      proposed_amount_cents?: number;
      proposed_reply?: string;
      action_type?: string;
      reviewer_note: string;
    }
  ) =>
    request<ApprovalRequest>(`/api/v1/approvals/${id}/revise`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAgentRuns: () => request<AgentRun[]>("/api/v1/agent-runs"),
  getAgentRun: (id: string) => request<AgentRunDetail>(`/api/v1/agent-runs/${id}`),
  listPolicies: () => request<PolicyDocument[]>("/api/v1/policies"),
  searchPolicies: (q: string) =>
    request<PolicyReference[]>(`/api/v1/policies/search?q=${encodeURIComponent(q)}`),
  createPolicy: (payload: {
    title: string;
    category: string;
    content: string;
    change_summary?: string;
  }) =>
    request<PolicyDocument>("/api/v1/policies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePolicy: (
    id: string,
    payload: {
      title?: string;
      category?: string;
      content?: string;
      change_summary?: string;
      is_active?: boolean;
    }
  ) =>
    request<PolicyDocument>(`/api/v1/policies/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  reindexPolicy: (id: string) =>
    request<PolicyDocument>(`/api/v1/policies/${id}/reindex`, { method: "POST" }),
  getEvaluations: () => request<EvaluationOverview>("/api/v1/evaluations"),
  getPublicEvalSummary: () =>
    request<{
      available: boolean;
      dataset_version?: string;
      provider?: string;
      model?: string;
      mode?: string;
      total_cases?: number;
      passed_cases?: number;
      metrics?: EvaluationRunSummary["metrics"];
    }>("/api/v1/evaluations/public-summary"),
  runEvaluation: (mode: "deterministic" | "live" = "deterministic") =>
    request<EvaluationRunSummary>("/api/v1/evaluations/run", {
      method: "POST",
      body: JSON.stringify({ mode }),
    }),
};
