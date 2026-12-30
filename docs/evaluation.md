# Evaluation Methodology

- **Dataset:** `evaluation/datasets/support_eval_v1.json` (55 labeled synthetic cases across 15+ categories: standard refunds, outside window, already refunded, missing order, damaged items, late delivery, subscription cancellation, duplicate charge, ambiguous, duplicate ticket, conflicting evidence, prompt injection, unauthorized tool attempt, duplicate execution, policy version drift, provider timeout).
- **Runner:** `python evaluation/runner/run_eval.py --mode deterministic`
- **Deterministic vs. Live Separation:** Zero-key deterministic evaluations are strictly labeled `mode: "deterministic"` and report `token_usage: null`. Live LLM scores are never claimed unless an API key is configured and `--mode live` is actually executed.
- **Reports:** Persisted to `evaluation_runs` / `evaluation_results` DB tables and exported to `evaluation/reports/latest_report.json` and `evaluation/reports/latest_report.md`.
