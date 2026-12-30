# Architecture Overview

```mermaid
flowchart TB
  User["Browser (Desktop / Mobile)"] --> Next["Next.js App Router (Vercel)"]
  Next --> Proxy["Same-Origin Server Proxy (/api/proxy/*)"]
  Proxy --> API["FastAPI REST API (Railway / Render)"]
  API --> Sec["Signed HttpOnly Cookie + CSRF + Rate Limit"]
  API --> Graph["LangGraph StateGraph"]
  Graph --> Guard["Injection Scanner + Tool Allowlist"]
  Graph --> Rules["Deterministic Eligibility Rules"]
  Graph --> HITL["interrupt() / Command(resume=...)"]
  Graph --> Ckpt["SQLAlchemy Checkpoint Saver"]
  API --> DB[("PostgreSQL (prod) / SQLite (local)")]
  Ckpt --> DB
  API --> LF["Optional Langfuse Tracer"]
```

## Key Components
- **Same-origin API Proxy:** `frontend/app/api/proxy/[...path]/route.ts` forwards cookies, CSRF headers, and trace IDs server-side without exposing backend credentials.
- **Stateful LangGraph Engine:** 11 nodes (`validate_ticket` → `classify_ticket` → `retrieve_policy` → `lookup_order` → `evaluate_eligibility` → `draft_proposal` → `validate_proposal` → `human_review` [interrupt] → conditional route → `execute_approved_sandbox_action` → `draft_customer_reply` → `finalize_ticket`).
- **Durable SQL Checkpointer:** `backend/app/agents/checkpointer.py` stores checkpoints and pending writes in `langgraph_checkpoints` and `langgraph_checkpoint_writes`, surviving server restarts on both SQLite and PostgreSQL.
- **Version-Bound Approval:** Proposals are hashed across action type, order ID, amount, currency, and cited policy version numbers. Any edit or policy update invalidates approval.
- **Idempotency:** `action_executions` enforces `UNIQUE(workspace_id, idempotency_key)` and order refund balance checks inside DB transactions.
