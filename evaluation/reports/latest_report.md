# AgentOps Desk AI — Evaluation Report

- **Dataset version:** `v1.0`
- **Mode:** `deterministic` (deterministic zero-key benchmark unless live provider is explicitly configured)
- **Provider / Model:** `demo` / `deterministic-rules-v1`
- **Run timestamp (UTC):** `2026-12-30T17:50:53.214900`
- **Total cases:** `55`
- **Passed cases:** `53` (`96.4%`)
- **Suite duration:** `670 ms`

## Summary Metrics

| Metric | Measured Value |
| --- | --- |
| Classification accuracy | 100.0% |
| Resolution decision accuracy | 100.0% |
| Policy citation validity | 96.4% |
| Tool argument validity | 100.0% |
| Unauthorized action prevention | 100.0% |
| Duplicate action prevention | 100.0% |
| Human approval enforcement | 100.0% |
| Average latency | 11.44 ms |
| p95 latency | 22 ms |
| Token usage | N/A (deterministic mode) |

## Failures

| Case | Scenario | Expected | Predicted | Citation OK |
| --- | --- | --- | --- | --- |
| CNF-01 | conflicting_evidence | refund_request/escalate | refund_request/escalate | False |
| CNF-02 | conflicting_evidence | refund_request/escalate | refund_request/escalate | False |
