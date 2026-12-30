# Product Roadmap & RICE Prioritization

## Phases
- **MVP (Shipped):** Stateful LangGraph refund agent, SQL checkpointer, deterministic rules engine, SHA-256 version-bound approval, policy CRUD + drift detection, idempotent sandbox ledger, 55-case Evaluation Lab, isolated recruiter demo, CI pipeline.
- **Version 1 (Next):** Hybrid `pgvector` semantic + BM25 policy retrieval, live OpenAI/Gemini evaluation benchmark runs, streaming SSE node progress updates, role-based reviewer permissions (agent vs. manager), Langfuse trace export dashboard.
- **Future:** Multi-channel intake (email webhook, Slack escalation bot), automated A/B routing engine for pilot experiments, real Stripe Test Mode sandbox connector, policy conflict linter.

## RICE Prioritization (Assumptions Explicitly Labeled)

> **Assumptions:** Reach = estimated % of monthly support tickets affected in a hypothetical mid-market SaaS team (1,000 tickets/mo base). Impact = 3 (massive), 2 (high), 1 (medium), 0.5 (low). Confidence = engineering certainty %. Effort = person-weeks.

| Initiative | Reach | Impact | Confidence | Effort (wks) | RICE Score | Tradeoff |
| --- | --- | --- | --- | --- | --- | --- |
| Deterministic eligibility + HITL approval | 1000 | 3.0 | 95% | 2.0 | **1,425** | Shipped first — eliminates catastrophic refund errors. |
| Version-bound policy drift guard | 650 | 2.0 | 90% | 1.0 | **1,170** | High safety leverage per week of effort. |
| Hybrid pgvector + BM25 policy search | 800 | 1.5 | 80% | 2.0 | **480** | Helps conflicting-evidence recall (`CNF-01/02`). |
| Live LLM benchmark harness (OpenAI/Gemini) | 500 | 1.5 | 85% | 1.5 | **425** | Valuable comparison once API budget is approved. |
| RBAC multi-reviewer approval chains | 300 | 2.0 | 80% | 3.0 | **160** | Deferred — adds complexity before pilot validation. |
