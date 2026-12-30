# API Reference

Base prefix: `/api/v1` (plus `/health` and `/ready`). Full interactive OpenAPI/Swagger documentation is served at `/docs`.

| Method | Endpoint | Auth / CSRF | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Service status, version, provider |
| `GET` | `/ready` | Public | Database & checkpointer readiness |
| `POST` | `/api/v1/demo/session` | Public | Create/resume isolated demo workspace & HttpOnly session cookie |
| `POST` | `/api/v1/demo/reset` | Session + CSRF | Reset current isolated workspace to seeded scenarios |
| `GET` | `/api/v1/dashboard?days=30` | Session | DB-backed KPIs, charts, pending approvals, activity |
| `GET` | `/api/v1/analytics` | Session | Resolution buckets, outcomes, retrieval stats, cost |
| `GET` | `/api/v1/tickets` | Session | Searchable, filterable, paginated inbox |
| `POST` | `/api/v1/tickets` | Session + CSRF | Create ticket with Pydantic validation |
| `GET` | `/api/v1/tickets/{id}` | Session | Full ticket detail, order, runs, approvals, actions, audit |
| `POST` | `/api/v1/tickets/{id}/investigate` | Session + CSRF | Execute LangGraph investigation until `interrupt()` |
| `POST` | `/api/v1/tickets/{id}/escalate` | Session + CSRF | Manual escalation superseding pending proposals |
| `GET` | `/api/v1/approvals` | Session | List approval requests with status filter |
| `POST` | `/api/v1/approvals/{id}/approve` | Session + CSRF | Hash/policy-checked approval + resume graph |
| `POST` | `/api/v1/approvals/{id}/reject` | Session + CSRF | Reject with reason, halt action, resume graph |
| `POST` | `/api/v1/approvals/{id}/revise` | Session + CSRF | Create new version & invalidate prior hash |
| `GET` | `/api/v1/policies` | Session | List versioned policy documents |
| `GET` | `/api/v1/policies/search?q=...` | Session | Weighted TF-IDF retrieval over active policies |
| `POST` | `/api/v1/policies` | Session + CSRF | Create & index policy document |
| `PATCH` | `/api/v1/policies/{id}` | Session + CSRF | Update (increments version & reindexes) |
| `POST` | `/api/v1/policies/{id}/reindex` | Session + CSRF | Re-chunk & reindex current policy version |
| `GET` | `/api/v1/agent-runs` | Session | List checkpointed agent runs |
| `GET` | `/api/v1/agent-runs/{id}` | Session | Run detail with event timeline |
| `GET` | `/api/v1/evaluations` | Session | Runs, metrics, 55-case results |
| `GET` | `/api/v1/evaluations/public-summary` | Public | Latest measured benchmark summary |
| `POST` | `/api/v1/evaluations/run` | Session + CSRF | Trigger evaluation run (`deterministic` or `live`) |
