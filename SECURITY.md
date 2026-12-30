# Security Policy & Controls

## Implemented Security Controls
- **Workspace Isolation:** Every database query filters by the caller's signed session `workspace_id`.
- **Session & CSRF Protection:** `HttpOnly`, `SameSite=Lax` (`Secure` in production) signed cookies via `itsdangerous` + double-submit `X-CSRF-Token` validation on mutations.
- **Prompt Injection Defense:** Ticket text and retrieved docs are treated as untrusted data. Regex + structural scanning flags instruction overrides, secret exfiltration, and direct tool hijacking (`security_flagged=true`) and routes to escalation.
- **Tool Allowlist:** Read-only and mutating tools are strictly separated in `backend/app/tools/registry.py`. Arbitrary code or SQL execution is prohibited.
- **Deterministic Authorization:** LLM outputs alone can never authorize a refund. Financial decisions pass through `evaluate_refund_eligibility`, SHA-256 proposal hash validation, policy version drift checks, and explicit confirmation checkboxes.
- **Idempotency:** Unique `(workspace_id, idempotency_key)` constraint prevents duplicate refunds.
- **Secret Hygiene:** Structured JSON logging redacts API keys, Bearer tokens, and DB connection passwords. No secrets are committed to Git.

## Reporting a Vulnerability
Do not open a public issue with sensitive details. Contact Gunjan Jain via GitHub profile `https://github.com/Gunjannnn30`.
