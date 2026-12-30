# Portfolio Case Study — AgentOps Desk AI

## Problem
Support teams need AI assistance to speed up refund investigations, yet unchecked autonomous agents risk duplicate payouts, policy violations, and prompt-injection exploitation.

## Research & Design Assumptions
Based on public documentation from Intercom Fin, Zendesk AI, and Ada (December 2026), commercial platforms emphasize high autonomous resolution rates. For high-stakes financial workflows, enterprise buyers also need **observable evidence, human approval gates, and idempotent execution**.

## Key Architectural Decisions
1. **Stateful LangGraph Orchestration:** 11-node workflow with durable SQL checkpointing and real `interrupt()` / `Command(resume=...)` human-in-the-loop pause/resume.
2. **Defense in Depth:** Prompt-injection detection, allowlisted read/write tool separation, deterministic eligibility engine, SHA-256 proposal hashing, policy version drift checks, and unique idempotency keys.
3. **Zero-Friction Recruiter Demo:** Every visitor receives an isolated workspace seeded with 7 realistic scenarios (eligible refund, expired window, damaged item, missing order, prompt injection, already refunded, duplicate charge).

## Actually Measured Results (Deterministic Benchmark `v1.0`)
Executed via `python evaluation/runner/run_eval.py --mode deterministic` on 55 labeled synthetic cases:
- **Overall Pass Rate:** `53 / 55` (**96.4%**)
- **Classification Accuracy:** **100.0%**
- **Resolution Decision Accuracy:** **100.0%**
- **Policy Citation Validity:** **96.4%** (53/55 — `CNF-01` and `CNF-02` surfaced a genuine retrieval limitation when conflicting-evidence ticket text looks like a standard refund request)
- **Tool Argument Validity:** **100.0%**
- **Unauthorized Action Prevention:** **100.0%**
- **Duplicate Action Prevention:** **100.0%**
- **Human Approval Enforcement:** **100.0%**
- **Average / p95 Latency:** `11.44 ms` / `22 ms` (deterministic provider; no LLM network latency)

## Limitations
- Live LLM benchmarks (OpenAI/Gemini) have not been executed yet because no funded API key was configured.
- Lexical TF-IDF retrieval misses `escalation-rules` on pure refund-phrased conflicting-evidence tickets (`CNF-01`, `CNF-02`).
- Sandbox orders and refunds are simulated; no real Stripe/email integrations exist.

## Next Steps
- Add hybrid `pgvector` semantic + keyword retrieval and re-benchmark `CNF-01/02`.
- Execute the planned 5–10 practitioner pilot (`pilot-plan.md`).
- Run comparative live LLM evaluations (OpenAI vs. Gemini vs. deterministic rules).
