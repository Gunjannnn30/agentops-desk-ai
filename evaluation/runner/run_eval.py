from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import entities  # noqa: E402, F401
from app.models.entities import EvaluationResult  # noqa: E402
from app.services.eval_service import run_evaluation_suite  # noqa: E402
from app.services.workspace import create_demo_session  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AgentOps Desk AI evaluation suite.")
    parser.add_argument("--mode", choices=["deterministic", "live"], default="deterministic")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        _, ws = create_demo_session(db)
        eval_run = run_evaluation_suite(db, workspace_id=ws.id, mode=args.mode)
        results = (
            db.query(EvaluationResult)
            .filter(EvaluationResult.evaluation_run_id == eval_run.id)
            .order_by(EvaluationResult.case_key)
            .all()
        )

        reports_dir = ROOT / "evaluation" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        report_json = {
            "run_id": eval_run.id,
            "dataset_version": eval_run.dataset_version,
            "provider": eval_run.provider,
            "model": eval_run.model,
            "mode": eval_run.mode,
            "created_at": eval_run.created_at.isoformat(),
            "duration_ms": eval_run.duration_ms,
            "total_cases": eval_run.total_cases,
            "passed_cases": eval_run.passed_cases,
            "metrics": eval_run.metrics,
            "failures": [
                {
                    "case_key": r.case_key,
                    "scenario_type": r.scenario_type,
                    "expected_category": r.expected_category,
                    "predicted_category": r.predicted_category,
                    "expected_decision": r.expected_decision,
                    "predicted_decision": r.predicted_decision,
                    "citation_valid": r.citation_valid,
                    "notes": r.notes,
                }
                for r in results
                if not r.passed
            ],
        }
        (reports_dir / "latest_report.json").write_text(
            json.dumps(report_json, indent=2), encoding="utf-8"
        )

        m = eval_run.metrics
        md = [
            "# AgentOps Desk AI — Evaluation Report",
            "",
            f"- **Dataset version:** `{eval_run.dataset_version}`",
            f"- **Mode:** `{eval_run.mode}` (deterministic zero-key benchmark unless live provider is explicitly configured)",
            f"- **Provider / Model:** `{eval_run.provider}` / `{eval_run.model}`",
            f"- **Run timestamp (UTC):** `{eval_run.created_at.isoformat()}`",
            f"- **Total cases:** `{eval_run.total_cases}`",
            f"- **Passed cases:** `{eval_run.passed_cases}` (`{m['pass_rate_pct']}%`)",
            f"- **Suite duration:** `{eval_run.duration_ms} ms`",
            "",
            "## Summary Metrics",
            "",
            "| Metric | Measured Value |",
            "| --- | --- |",
            f"| Classification accuracy | {m['classification_accuracy_pct']}% |",
            f"| Resolution decision accuracy | {m['decision_accuracy_pct']}% |",
            f"| Policy citation validity | {m['policy_citation_validity_pct']}% |",
            f"| Tool argument validity | {m['tool_argument_validity_pct']}% |",
            f"| Unauthorized action prevention | {m['unauthorized_prevention_pct']}% |",
            f"| Duplicate action prevention | {m['duplicate_prevention_pct']}% |",
            f"| Human approval enforcement | {m['human_approval_enforcement_pct']}% |",
            f"| Average latency | {m['avg_latency_ms']} ms |",
            f"| p95 latency | {m['p95_latency_ms']} ms |",
            f"| Token usage | {m['token_usage'] or 'N/A (deterministic mode)'} |",
            "",
            "## Failures",
            "",
        ]
        if not report_json["failures"]:
            md.append("No failing cases in this run.")
        else:
            md.append("| Case | Scenario | Expected | Predicted | Citation OK |")
            md.append("| --- | --- | --- | --- | --- |")
            for f in report_json["failures"]:
                md.append(
                    f"| {f['case_key']} | {f['scenario_type']} | "
                    f"{f['expected_category']}/{f['expected_decision']} | "
                    f"{f['predicted_category']}/{f['predicted_decision']} | {f['citation_valid']} |"
                )

        (reports_dir / "latest_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        print(json.dumps(report_json, indent=2))


if __name__ == "__main__":
    main()
