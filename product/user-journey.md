# User Journey Map — Ticket Arrival to Audited Resolution

```mermaid
flowchart LR
  A["1. Intake\nTicket arrives"] --> B["2. Guard & Triage\nInjection scan + classify"]
  B --> C["3. Evidence\nPolicy chunks + order lookup"]
  C --> D["4. Rules Engine\nDeterministic eligibility"]
  D --> E["5. HITL Pause\nLangGraph interrupt()"]
  E -->|Approve| F["6. Execute Once\nIdempotent sandbox refund"]
  E -->|Revise| G["New Proposal Version\nPrior hash invalidated"]
  G --> E
  E -->|Reject| H["Rejected\nNo action executed"]
  F --> I["7. Audit & Metrics\nDraft reply + KPI update"]
```

| Stage | User Action | System Behavior | Emotional Goal / Friction Removed |
| --- | --- | --- | --- |
| Intake | Customer submits refund request | Ticket stored in isolated workspace | Eliminates lost context |
| Investigation | Agent clicks **Run Investigation** | LangGraph runs 7 nodes + tool calls | Replaces 4+ tab lookups |
| Review | Manager inspects order + policy excerpts | Displays exact version & SHA-256 hash | Builds trust via observable evidence |
| Decision | Manager approves, revises, or rejects | Revalidates policy versions; resumes graph | Prevents accidental or stale refunds |
| Execution | System runs approved sandbox refund | Unique idempotency key blocks replays | Eliminates duplicate payout anxiety |
| Post-Mortem | PM / AI Ops inspects Analytics & Runs | Real DB KPIs & immutable audit log | Makes compliance review effortless |
