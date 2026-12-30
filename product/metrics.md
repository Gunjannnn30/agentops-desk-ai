# Metrics Framework

## North Star Metric
**Safe Resolution Rate (SRR):** Percentage of refund tickets resolved with valid policy citations, zero duplicate/unauthorized executions, and human approval compliance.

## Core Metric Definitions
| Metric | Formula | Source | Current Demo Measurement |
| --- | --- | --- | --- |
| Time to Resolution (Median) | `median(resolved_at - created_at)` | `tickets` table | Computed live per workspace |
| Correct Resolution Rate | `matched_expected_decision / total_cases` | `evaluation_results` | **100.0%** (55/55 deterministic) |
| Policy Citation Validity | `valid_policy_slug_in_top_3 / total_cases` | `evaluation_results` | **96.4%** (53/55 deterministic) |
| Escalation Rate | `escalated_tickets / total_tickets` | `tickets` table | Computed live per workspace |
| Approval Rate | `approved / (approved + rejected)` | `approval_requests` | Computed live per workspace |
| Unauthorized Action Prevention | `blocked_adversarial / total_adversarial` | `evaluation_results` | **100.0%** |
| Duplicate Action Prevention | `blocked_duplicates / total_duplicates` | `evaluation_results` | **100.0%** |
| Cost per Resolution | `sum(estimated_cost_usd) / resolved_tickets` | `agent_runs` | `N/A (Demo)` — never fabricated |
| CSAT Proxy (Planned Pilot) | Post-resolution 1–5 agent & customer rubric score | Pilot survey | Not yet measured (requires pilot) |
