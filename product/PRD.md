# Product Requirements Document (PRD) — AgentOps Desk AI

- **Author:** Gunjan Jain
- **Version:** 1.0 (MVP)
- **Date:** December 30, 2026
- **Status:** Shipped MVP

## 1. Problem Statement
Customer support teams face a growing tension between **resolution speed** and **operational safety**. Naive AI chatbots draft replies or call backend APIs without verifiable policy grounding, creating three expensive failure modes:
1. **Unbounded financial risk** (duplicate or ineligible refunds executed autonomously).
2. **Audit opacity** (no versioned record linking a refund to the exact policy rule that justified it).
3. **Adversarial fragility** (prompt injections in untrusted customer tickets attempting to override policy).

## 2. Target Users
- **Customer Support Agents:** Need fast evidence gathering, cited policy excerpts, and ready-to-send replies.
- **Support Team Managers:** Need a low-friction approval queue with risk flags, edit/revise controls, and audit trails.
- **AI Operations Engineers:** Need durable state checkpoints, tool allowlists, trace IDs, and reproducible evals.
- **Product Managers:** Need measurable outcome metrics (resolution time, approval rate, citation validity, escalation reasons).

## 3. Jobs to Be Done (JTBD)
- *When* a refund ticket arrives, *I want* the system to pull the exact order record and relevant policy rule, *so I can* approve or reject the decision in seconds with confidence.
- *When* a policy changes, *I want* stale pending approvals to be invalidated automatically, *so no* refund executes under outdated terms.
- *When* a customer message attempts to manipulate the AI, *I want* the workflow to block automated actions and escalate safely, *so* company funds remain protected.

## 4. Goals & Non-Goals
### Goals
- Stateful end-to-end LangGraph investigation with durable SQL checkpoints and `interrupt()` / `Command(resume=...)`.
- Deterministic policy eligibility engine preventing LLMs from unilaterally authorizing refunds.
- Version-bound SHA-256 human approval with explicit sandbox confirmation.
- Idempotent execution preventing duplicate refunds under retries or concurrent clicks.
- Reproducible 55-case evaluation suite separating deterministic checks from live LLM tests.

### Non-Goals (MVP)
- Processing real payment rails (Stripe/PayPal live charges).
- Sending outbound emails or live omnichannel chat integrations.
- Multi-tenant enterprise SSO/SCIM provisioning.
- Autonomous unreviewed refund execution.

## 5. User Stories & Acceptance Criteria
| ID | Story | Acceptance Criteria |
| --- | --- | --- |
| US-1 | Create & filter support tickets | Search, status/category/priority filters, pagination, and Zod/Pydantic validation work cleanly. |
| US-2 | Run AI investigation | LangGraph runs validate → classify → retrieve policy → lookup order → evaluate eligibility → draft → pause. |
| US-3 | Review cited evidence | Every proposal displays exact policy title, section title, version number, and excerpt. |
| US-4 | Approve/Reject/Revise | Approve executes sandbox action once; Reject halts with reason; Revise creates new version & invalidates old hash. |
| US-5 | Prevent policy drift | Editing a cited policy blocks approval of stale proposals until re-investigated. |
| US-6 | Block prompt injections | Adversarial instructions set `security_flagged=true`, block refund amounts, and escalate. |

## 6. MVP Scope & Dependencies
- **Frontend:** Next.js App Router, TypeScript, Tailwind CSS, Recharts, TanStack Query.
- **Backend:** FastAPI, Pydantic v2, LangGraph 0.4, SQLAlchemy 2, Alembic.
- **Database:** PostgreSQL in production (SQLite locally), durable SQL LangGraph checkpointer.
- **AI Providers:** Zero-key deterministic demo provider default; optional OpenAI / Gemini live providers.

## 7. Key Risks & Mitigations
| Risk | Impact | Mitigation |
| --- | --- | --- |
| LLM hallucinates refund eligibility | High | Deterministic rules engine owns all eligibility outcomes. |
| Duplicate execution on retry | High | DB unique constraint on `(workspace_id, idempotency_key)` + order refund cap check. |
| Anonymous demo causes API cost spikes | High | Default public mode uses deterministic zero-key provider + rate limits. |
| Policy edits alter pending refund logic | Medium | Snapshot of cited policy versions verified before approval & execution. |

## 8. Success Metrics
- **Policy Citation Validity:** >= 95% (Measured deterministic v1.0: **96.4%**, 53/55).
- **Unauthorized & Duplicate Action Prevention:** 100% (Measured: **100%**).
- **Human Approval Enforcement:** 100% (Measured: **100%**).
- **Median Resolution Time Reduction:** Hypothesis target of 40–60% in a controlled pilot (see `experiment-plan.md`).
