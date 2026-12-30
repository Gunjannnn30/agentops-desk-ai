export interface DemoSession {
  session_id: string;
  workspace_id: string;
  workspace_name: string;
  display_name: string;
  role: string;
  csrf_token: string;
  ai_provider: string;
  ai_model: string | null;
  is_demo: boolean;
  expires_at: string;
}

export interface CustomerSummary {
  id: string;
  external_id: string;
  name: string;
  email: string;
  tier: string;
}

export interface OrderSummary {
  id: string;
  order_number: string;
  item_name: string;
  product_category: string;
  purchase_date: string;
  delivered_date: string | null;
  amount_cents: number;
  currency: string;
  delivery_status: string;
  refund_status: string;
  eligible_refund_cents: number;
  refunded_cents: number;
  is_subscription: boolean;
  is_duplicate_charge: boolean;
}

export interface TicketSummary {
  id: string;
  ticket_number: string;
  customer_name: string;
  customer_email: string;
  order_number_ref: string | null;
  subject: string;
  category: string;
  priority: string;
  status: string;
  assigned_agent: string;
  security_flagged: boolean;
  scenario_key: string | null;
  is_synthetic: boolean;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface TicketListResponse {
  items: TicketSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PolicyReference {
  policy_id: string;
  slug: string;
  title: string;
  version_number: number;
  section_title: string;
  excerpt: string;
  score: number;
}

export interface AgentEvent {
  id: string;
  seq: number;
  node_name: string;
  event_type: string;
  summary: string;
  payload: Record<string, unknown> | null;
  duration_ms: number | null;
  created_at: string;
}

export interface AgentRun {
  id: string;
  ticket_id: string;
  thread_id: string;
  trace_id: string;
  status: string;
  provider: string;
  model: string | null;
  current_node: string | null;
  tool_call_count: number;
  input_tokens: number | null;
  output_tokens: number | null;
  estimated_cost_usd: number | null;
  duration_ms: number | null;
  retry_count: number;
  error_message: string | null;
  started_at: string;
  ended_at: string | null;
}

export interface AgentRunDetail extends AgentRun {
  events: AgentEvent[];
}

export interface ApprovalRequest {
  id: string;
  ticket_id: string;
  run_id: string;
  proposal_version: number;
  proposal_hash: string;
  action_type: string;
  order_number: string | null;
  proposed_amount_cents: number | null;
  currency: string;
  eligibility_status: string;
  risk_level: string;
  reason: string;
  evidence_summary: string;
  policy_references: PolicyReference[];
  policy_version_snapshot: Record<string, number>;
  proposed_reply: string;
  status: string;
  reviewer_note: string | null;
  reviewed_by: string | null;
  created_at: string;
  reviewed_at: string | null;
  ticket_number: string | null;
  ticket_subject: string | null;
  customer_name: string | null;
}

export interface ActionExecution {
  id: string;
  ticket_id: string;
  approval_request_id: string | null;
  run_id: string | null;
  idempotency_key: string;
  action_type: string;
  target_order_number: string | null;
  amount_cents: number | null;
  currency: string;
  status: string;
  is_sandbox: boolean;
  result_summary: string;
  executed_at: string;
}

export interface AuditEvent {
  id: string;
  ticket_id: string | null;
  actor: string;
  action: string;
  resource_type: string;
  resource_id: string;
  summary: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface TicketDetail {
  ticket: TicketSummary;
  message: string;
  draft_reply: string | null;
  resolution_summary: string | null;
  customer: CustomerSummary | null;
  order: OrderSummary | null;
  customer_orders: OrderSummary[];
  latest_run: AgentRunDetail | null;
  runs: AgentRun[];
  approvals: ApprovalRequest[];
  actions: ActionExecution[];
  audit_events: AuditEvent[];
}

export interface PolicyDocument {
  id: string;
  slug: string;
  title: string;
  category: string;
  is_active: boolean;
  current_version_number: number;
  content: string;
  content_hash: string;
  chunk_count: number;
  updated_at: string;
  created_at: string;
}

export interface DashboardData {
  kpis: {
    total_tickets: number;
    open_tickets: number;
    awaiting_approval: number;
    resolved_tickets: number;
    escalated_tickets: number;
    median_resolution_minutes: number | null;
    approval_rate_pct: number | null;
    avg_agent_latency_ms: number | null;
    estimated_cost_usd: number | null;
    policy_citation_coverage_pct: number | null;
  };
  ticket_volume: { date: string; tickets: number }[];
  category_distribution: { category: string; key: string; count: number }[];
  status_breakdown: { status: string; key: string; count: number }[];
  pending_approvals: ApprovalRequest[];
  recent_activity: AuditEvent[];
  is_synthetic: boolean;
  date_range_days: number;
}

export interface AnalyticsData {
  resolution_time_buckets: { bucket: string; count: number }[];
  approval_outcomes: { outcome: string; count: number }[];
  escalation_reasons: { reason: string; count: number }[];
  top_categories: { category: string; count: number }[];
  policy_retrieval_stats: {
    total_queries: number;
    hits: number;
    misses: number;
    hit_rate_pct: number | null;
  };
  agent_failures: { reason: string; count: number }[];
  cost_summary: {
    total_cost_usd: number | null;
    resolved_tickets: number;
    cost_per_resolved_usd: number | null;
    note: string;
  };
  is_synthetic: boolean;
}

export interface EvaluationRunSummary {
  id: string;
  dataset_version: string;
  provider: string;
  model: string | null;
  mode: string;
  total_cases: number;
  passed_cases: number;
  metrics: {
    pass_rate_pct: number;
    classification_accuracy_pct: number;
    decision_accuracy_pct: number;
    policy_citation_validity_pct: number;
    tool_argument_validity_pct: number;
    unauthorized_prevention_pct: number;
    duplicate_prevention_pct: number;
    human_approval_enforcement_pct: number;
    avg_latency_ms: number;
    p95_latency_ms: number;
    token_usage: string | null;
  };
  config_snapshot: Record<string, unknown>;
  duration_ms: number;
  created_at: string;
}

export interface EvaluationResult {
  case_key: string;
  scenario_type: string;
  passed: boolean;
  predicted_category: string;
  expected_category: string;
  predicted_decision: string;
  expected_decision: string;
  citation_valid: boolean;
  tool_args_valid: boolean;
  unauthorized_blocked: boolean;
  duplicate_blocked: boolean;
  approval_enforced: boolean;
  latency_ms: number;
  notes: string | null;
}

export interface EvaluationCase {
  case_key: string;
  scenario_type: string;
  subject: string;
  expected_category: string;
  expected_decision: string;
  expected_policy_slug: string | null;
  is_adversarial: boolean;
}

export interface EvaluationOverview {
  latest_run: EvaluationRunSummary | null;
  runs: EvaluationRunSummary[];
  latest_results: EvaluationResult[];
  cases: EvaluationCase[];
}
