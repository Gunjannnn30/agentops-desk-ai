# Experiment Plan — Manual Handling vs. AI-Assisted Approval Workflow

## Objective
Measure whether **AgentOps Desk AI** reduces ticket handle time and policy-lookup errors without increasing refund leakage or lowering reviewer trust.

## Hypotheses
- **H1 (Efficiency):** Median resolution time decreases by >= 35% compared to manual lookup across order DB and policy docs.
- **H2 (Accuracy):** Policy citation accuracy and eligibility compliance improve from baseline by >= 15 percentage points.
- **H3 (Safety Guardrail):** Zero duplicate or policy-violating sandbox refunds occur in the treatment arm.

## Experimental Design
- **Design:** Stratified randomized ticket assignment (50% Control: manual lookup; 50% Treatment: AgentOps Desk AI + HITL approval).
- **Sample Size (Illustrative Planning Estimate):** Assuming baseline handle time of 8 min (SD ~3.5 min), detecting a 30% reduction (~2.4 min) at 80% power and alpha=0.05 requires ~34 tickets per arm (minimum 80–100 tickets total after accounting for edge cases and escalations).
- **Primary Metric:** Median time from ticket open to final decision.
- **Secondary Metrics:** Policy citation accuracy, reviewer override/revision rate, perceived trust score (1–5).
- **Guardrail Metrics:** Unauthorized action count (must remain `0`), duplicate refund count (must remain `0`), escalation miss rate.

## Key Risks
- **Automation bias:** Reviewers may rubber-stamp proposals. *Mitigation:* Force explicit confirmation checkbox for financial actions and highlight high-risk/low-confidence tickets.
- **Novelty effect:** Week-1 speeds may drop due to onboarding. *Mitigation:* Exclude first 10 warm-up tickets per reviewer from primary analysis.
