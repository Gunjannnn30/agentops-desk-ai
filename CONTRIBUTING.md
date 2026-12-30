# Contributing to AgentOps Desk AI

1. Fork or branch from `main`.
2. Set up backend (`.venv` via `uv` or `python -m venv`) and frontend (`npm ci`) without Docker.
3. Add or update automated tests for any new workflow, policy rule, or UI feature.
4. Ensure `ruff check`, `pytest`, `npm run lint`, `npm run typecheck`, and `npm run build` pass.
5. Never commit real credentials, API keys, or customer PII.
