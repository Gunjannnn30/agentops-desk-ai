# Architecture & Product Decision Log

| Date | Decision | Rationale | Alternative Rejected |
| --- | --- | --- | --- |
| 2026-12-30 | Deterministic policy rules own refund eligibility | LLMs are probabilistic; financial approvals require reproducible, auditable rules. | Pure LLM tool-calling authorization. |
| 2026-12-30 | Custom SQLAlchemy LangGraph checkpointer | Works identically on SQLite (local/CI) and PostgreSQL (production) with zero Docker dependency. | In-memory saver (lost on restart). |
| 2026-12-30 | Version-bound SHA-256 proposal hash | Prevents stale approval execution after proposal edits or policy document updates. | Simple boolean `approved=true` flag on ticket. |
| 2026-12-30 | Same-origin Next.js `/api/proxy` route | Keeps HttpOnly session & CSRF cookies first-party and prevents leaking backend URLs/secrets. | Direct cross-origin browser calls with tokens in localStorage. |
| 2026-12-30 | Default `AI_PROVIDER=demo` for public visitors | Enables zero-key reproducibility and prevents anonymous visitors from causing API cost spikes. | Exposing a live funded OpenAI key to anonymous traffic. |
| 2026-12-30 | Keep `CNF-01/02` retrieval misses visible in eval report | Honest measurement builds engineering credibility; guides next iteration (hybrid retrieval). | Hardcoding case IDs to hit artificial 100%. |
