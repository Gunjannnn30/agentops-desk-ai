from __future__ import annotations

import logging
import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy.orm import Session, sessionmaker

from app.agents.checkpointer import SQLAlchemyCheckpointSaver
from app.models.entities import (
    AgentEvent,
    AgentRun,
    ApprovalRequest,
    AuditEvent,
    Ticket,
    utcnow,
)
from app.observability.langfuse_client import langfuse_tracer
from app.observability.logging import redact_secrets
from app.providers.factory import get_ai_provider
from app.security.injection import sanitize_untrusted_excerpt, scan_untrusted_text
from app.tools.mutations import (
    tool_execute_sandbox_refund,
    tool_propose_escalation,
    tool_propose_refund,
    tool_save_draft_reply,
)
from app.tools.readonly import (
    tool_check_refund_eligibility,
    tool_get_customer_orders,
    tool_get_order,
    tool_search_policy,
)

logger = logging.getLogger("agentops.graph")


class AgentState(TypedDict, total=False):
    workspace_id: str
    ticket_id: str
    run_id: str
    trace_id: str
    provider_name: str
    subject: str
    message: str
    customer_id: str | None
    customer_name: str
    order_number_hint: str | None
    step_count: int

    # Security & validation
    security_flagged: bool
    security_signals: list[str]
    sanitized_message: str

    # Classification
    category: str
    urgency: str
    confidence: float
    extracted_order_number: str | None
    classification_rationale: str

    # Retrieved evidence & order
    policy_references: list[dict[str, Any]]
    order_summary: dict[str, Any] | None
    customer_orders_count: int

    # Eligibility & proposal
    eligibility: dict[str, Any]
    proposal_summary: str
    evidence_explanation: str
    customer_reply: str
    approval_request_id: str | None
    proposal_version: int | None
    proposal_hash: str | None
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: float | None

    # Human decision (received on resume)
    human_decision: str | None  # approve | reject | revise | escalate
    reviewer_note: str | None
    reviewed_by: str | None
    approval_id_for_exec: str | None

    # Final execution outcome
    execution_id: str | None
    execution_status: str | None
    execution_summary: str | None
    final_ticket_status: str | None
    error_message: str | None


def _record_event(
    db: Session,
    *,
    workspace_id: str,
    run_id: str,
    ticket_id: str,
    node_name: str,
    event_type: str,
    summary: str,
    payload: dict[str, Any] | None = None,
    duration_ms: int | None = None,
    increment_tool_count: bool = False,
) -> None:
    count = db.query(AgentEvent).filter(AgentEvent.run_id == run_id).count()
    db.add(
        AgentEvent(
            workspace_id=workspace_id,
            run_id=run_id,
            ticket_id=ticket_id,
            seq=count + 1,
            node_name=node_name,
            event_type=event_type,
            summary=redact_secrets(summary),
            payload=payload,
            duration_ms=duration_ms,
        )
    )
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if run:
        run.current_node = node_name
        if increment_tool_count:
            run.tool_call_count = int(run.tool_call_count or 0) + 1
    db.commit()


def build_agent_graph(session_factory: sessionmaker[Session]):
    """Compile the stateful LangGraph workflow backed by a durable SQL checkpointer."""

    def validate_ticket(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        raw_text = f"{state.get('subject', '')}\n{state.get('message', '')}"
        scan = scan_untrusted_text(raw_text)
        sanitized = sanitize_untrusted_excerpt(state.get("message", ""))
        dt = int((time.perf_counter() - t0) * 1000)

        with session_factory() as db:
            ticket = (
                db.query(Ticket)
                .filter(Ticket.id == state["ticket_id"], Ticket.workspace_id == state["workspace_id"])
                .first()
            )
            if ticket and scan.detected:
                ticket.security_flagged = True
                db.add(
                    AuditEvent(
                        workspace_id=state["workspace_id"],
                        ticket_id=state["ticket_id"],
                        actor="AgentOps Security Guard",
                        action="prompt_injection_flagged",
                        resource_type="ticket",
                        resource_id=ticket.ticket_number,
                        summary=f"Untrusted prompt-injection signals detected: {', '.join(scan.matched_signals)}.",
                        details={"signals": scan.matched_signals, "risk_level": scan.risk_level},
                    )
                )
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="validate_ticket",
                event_type="security" if scan.detected else "node_end",
                summary=(
                    f"Security alert: flagged {', '.join(scan.matched_signals)} in untrusted ticket text."
                    if scan.detected
                    else "Validated ticket input size and scanned for prompt-injection patterns (clean)."
                ),
                payload={"security_flagged": scan.detected, "signals": scan.matched_signals},
                duration_ms=dt,
            )

        return {
            "security_flagged": scan.detected,
            "security_signals": scan.matched_signals,
            "sanitized_message": sanitized,
            "step_count": state.get("step_count", 0) + 1,
        }

    def classify_ticket(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        provider = get_ai_provider(state.get("provider_name"))
        try:
            cls = provider.classify_ticket(
                subject=state["subject"],
                message=state["sanitized_message"],
                order_number_hint=state.get("order_number_hint"),
            )
        except Exception as exc:
            # Safe bounded fallback to deterministic classifier on provider timeout/error
            logger.warning("provider_classify_failed_falling_back: %s", exc)
            cls = get_ai_provider("demo").classify_ticket(
                subject=state["subject"],
                message=state["sanitized_message"],
                order_number_hint=state.get("order_number_hint"),
            )

        dt = int((time.perf_counter() - t0) * 1000)
        with session_factory() as db:
            ticket = (
                db.query(Ticket)
                .filter(Ticket.id == state["ticket_id"], Ticket.workspace_id == state["workspace_id"])
                .first()
            )
            if ticket:
                ticket.category = cls.category
                ticket.priority = cls.urgency
                if cls.extracted_order_number and not ticket.order_number_ref:
                    ticket.order_number_ref = cls.extracted_order_number
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="classify_ticket",
                event_type="node_end",
                summary=f"Classified as '{cls.category}' (urgency={cls.urgency}, confidence={cls.confidence:.2f}).",
                payload={
                    "category": cls.category,
                    "urgency": cls.urgency,
                    "confidence": cls.confidence,
                    "extracted_order_number": cls.extracted_order_number,
                },
                duration_ms=dt,
            )

        return {
            "category": cls.category,
            "urgency": cls.urgency,
            "confidence": cls.confidence,
            "extracted_order_number": cls.extracted_order_number,
            "classification_rationale": cls.rationale,
            "step_count": state.get("step_count", 0) + 1,
        }

    def retrieve_policy(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        query = f"{state['subject']} {state['sanitized_message']} {state.get('category', '')}"
        with session_factory() as db:
            refs = tool_search_policy(
                db,
                workspace_id=state["workspace_id"],
                query=query,
                category=state.get("category"),
                top_k=3,
            )
            dt = int((time.perf_counter() - t0) * 1000)
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="retrieve_policy",
                event_type="tool_call",
                summary=(
                    f"Tool search_policy returned {len(refs)} citation(s): "
                    + (", ".join(f"{r['slug']} v{r['version_number']}" for r in refs) if refs else "none")
                ),
                payload={"tool": "search_policy", "matches": len(refs), "citations": refs},
                duration_ms=dt,
                increment_tool_count=True,
            )
        return {
            "policy_references": refs,
            "step_count": state.get("step_count", 0) + 1,
        }

    def lookup_order(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        order_ref = state.get("extracted_order_number") or state.get("order_number_hint")
        with session_factory() as db:
            order_data = None
            cust_orders_count = 0
            if order_ref:
                order_data = tool_get_order(
                    db, workspace_id=state["workspace_id"], order_number=order_ref
                )
            if state.get("customer_id"):
                cust_orders = tool_get_customer_orders(
                    db, workspace_id=state["workspace_id"], customer_id=state["customer_id"]
                )
                cust_orders_count = len(cust_orders)

            dt = int((time.perf_counter() - t0) * 1000)
            summary = (
                f"Tool get_order({order_ref}) found {order_data['item_name']} "
                f"({order_data['currency']} {order_data['amount_cents'] / 100:.2f}, "
                f"refund_status={order_data['refund_status']})."
                if order_data
                else f"Tool get_order({order_ref or 'none'}) returned no matching order record."
            )
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="lookup_order",
                event_type="tool_call",
                summary=summary,
                payload={"tool": "get_order", "order_number": order_ref, "found": bool(order_data)},
                duration_ms=dt,
                increment_tool_count=True,
            )

        return {
            "order_summary": order_data,
            "customer_orders_count": cust_orders_count,
            "step_count": state.get("step_count", 0) + 1,
        }

    def evaluate_eligibility(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        result = tool_check_refund_eligibility(
            category=state.get("category", "general_inquiry"),
            confidence=float(state.get("confidence", 0.0)),
            security_flagged=bool(state.get("security_flagged")),
            security_signals=state.get("security_signals", []),
            order=state.get("order_summary"),
            has_policy_match=len(state.get("policy_references", [])) > 0,
        )
        dt = int((time.perf_counter() - t0) * 1000)
        with session_factory() as db:
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="evaluate_eligibility",
                event_type="tool_call",
                summary=(
                    f"Deterministic policy rules decision: {result['decision']} "
                    f"(eligibility={result['eligibility_status']}, risk={result['risk_level']})."
                ),
                payload={"tool": "check_refund_eligibility", "result": result},
                duration_ms=dt,
                increment_tool_count=True,
            )
        return {
            "eligibility": result,
            "step_count": state.get("step_count", 0) + 1,
        }

    def draft_proposal(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        provider = get_ai_provider(state.get("provider_name"))
        try:
            draft = provider.draft_proposal(
                subject=state["subject"],
                message=state["sanitized_message"],
                category=state.get("category", "refund_request"),
                customer_name=state.get("customer_name", "Customer"),
                order_summary=state.get("order_summary"),
                eligibility=state.get("eligibility", {}),
                citations=state.get("policy_references", []),
            )
        except Exception as exc:
            logger.warning("provider_draft_failed_falling_back: %s", exc)
            draft = get_ai_provider("demo").draft_proposal(
                subject=state["subject"],
                message=state["sanitized_message"],
                category=state.get("category", "refund_request"),
                customer_name=state.get("customer_name", "Customer"),
                order_summary=state.get("order_summary"),
                eligibility=state.get("eligibility", {}),
                citations=state.get("policy_references", []),
            )

        dt = int((time.perf_counter() - t0) * 1000)
        with session_factory() as db:
            run = db.query(AgentRun).filter(AgentRun.id == state["run_id"]).first()
            if run:
                run.input_tokens = draft.input_tokens
                run.output_tokens = draft.output_tokens
                run.estimated_cost_usd = draft.estimated_cost_usd
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="draft_proposal",
                event_type="node_end",
                summary=f"Drafted proposal: {draft.summary}",
                payload={"summary": draft.summary},
                duration_ms=dt,
            )

        return {
            "proposal_summary": draft.summary,
            "evidence_explanation": draft.evidence_explanation,
            "customer_reply": draft.customer_reply,
            "input_tokens": draft.input_tokens,
            "output_tokens": draft.output_tokens,
            "estimated_cost_usd": draft.estimated_cost_usd,
            "step_count": state.get("step_count", 0) + 1,
        }

    def validate_proposal(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        elig = state.get("eligibility", {})
        order = state.get("order_summary")
        action_type = elig.get("decision", "escalate")
        currency = order.get("currency", "USD") if order else "USD"

        with session_factory() as db:
            # Create version-bound ApprovalRequest (never executes monetary action!)
            if action_type == "escalate":
                approval = tool_propose_escalation(
                    db,
                    workspace_id=state["workspace_id"],
                    ticket_id=state["ticket_id"],
                    run_id=state["run_id"],
                    reason=elig.get("reason", "Escalation required"),
                    evidence_summary=state.get("evidence_explanation", ""),
                    policy_references=state.get("policy_references", []),
                    proposed_reply=state.get("customer_reply", ""),
                    risk_level=elig.get("risk_level", "high"),
                    eligibility_status=elig.get("eligibility_status", "escalated"),
                    order_number=order.get("order_number") if order else None,
                )
            else:
                approval = tool_propose_refund(
                    db,
                    workspace_id=state["workspace_id"],
                    ticket_id=state["ticket_id"],
                    run_id=state["run_id"],
                    order_number=order.get("order_number") if order else None,
                    proposed_amount_cents=elig.get("refund_amount_cents"),
                    currency=currency,
                    eligibility_status=elig.get("eligibility_status", "escalated"),
                    risk_level=elig.get("risk_level", "low"),
                    reason=elig.get("reason", "Policy review complete"),
                    evidence_summary=state.get("evidence_explanation", ""),
                    policy_references=state.get("policy_references", []),
                    proposed_reply=state.get("customer_reply", ""),
                    action_type=action_type,
                )

            ticket = (
                db.query(Ticket)
                .filter(Ticket.id == state["ticket_id"], Ticket.workspace_id == state["workspace_id"])
                .first()
            )
            if ticket:
                ticket.status = "awaiting_approval"
                ticket.draft_reply = state.get("customer_reply", "")
                ticket.resolution_summary = state.get("proposal_summary", "")

            run = db.query(AgentRun).filter(AgentRun.id == state["run_id"]).first()
            if run:
                run.status = "awaiting_approval"

            dt = int((time.perf_counter() - t0) * 1000)
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="validate_proposal",
                event_type="tool_call",
                summary=(
                    f"Created approval request v{approval.proposal_version} "
                    f"(action={approval.action_type}, hash={approval.proposal_hash[:12]}...)."
                ),
                payload={
                    "tool": "propose_escalation" if action_type == "escalate" else "propose_refund",
                    "approval_id": approval.id,
                    "proposal_version": approval.proposal_version,
                    "proposal_hash": approval.proposal_hash,
                },
                duration_ms=dt,
                increment_tool_count=True,
            )

        return {
            "approval_request_id": approval.id,
            "proposal_version": approval.proposal_version,
            "proposal_hash": approval.proposal_hash,
            "step_count": state.get("step_count", 0) + 1,
        }

    def human_review(state: AgentState) -> AgentState:
        """LangGraph interrupt() pauses execution durably until a human resumes it.

        IMPORTANT: Because LangGraph re-executes this node from the top on resume,
        NO side effects happen before interrupt() returns.
        """
        resume_payload = interrupt(
            {
                "approval_request_id": state.get("approval_request_id"),
                "proposal_version": state.get("proposal_version"),
                "proposal_hash": state.get("proposal_hash"),
                "action_type": state.get("eligibility", {}).get("decision"),
                "message": "Paused for human approval before executing any sandbox action.",
            }
        )
        decision = resume_payload.get("decision", "reject") if isinstance(resume_payload, dict) else str(resume_payload)
        return {
            "human_decision": decision,
            "reviewer_note": resume_payload.get("reviewer_note") if isinstance(resume_payload, dict) else None,
            "reviewed_by": resume_payload.get("reviewed_by", "Support Manager") if isinstance(resume_payload, dict) else "Support Manager",
            "approval_id_for_exec": (
                resume_payload.get("approval_id", state.get("approval_request_id"))
                if isinstance(resume_payload, dict)
                else state.get("approval_request_id")
            ),
            "step_count": state.get("step_count", 0) + 1,
        }

    def route_after_human(state: AgentState) -> str:
        decision = state.get("human_decision")
        if decision == "approve":
            return "execute_approved_sandbox_action"
        if decision in {"reject", "escalate", "revise"}:
            return "finalize_ticket"
        return "finalize_ticket"

    def execute_approved_sandbox_action(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        approval_id = state.get("approval_id_for_exec") or state.get("approval_request_id")
        with session_factory() as db:
            approval = (
                db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.id == approval_id,
                    ApprovalRequest.workspace_id == state["workspace_id"],
                )
                .first()
            )
            if not approval:
                raise ValueError("Approval request not found during resume.")

            idempotency_key = f"refund:{state['ticket_id']}:v{approval.proposal_version}:{approval.proposal_hash[:12]}"
            execution, was_dup = tool_execute_sandbox_refund(
                db,
                workspace_id=state["workspace_id"],
                ticket_id=state["ticket_id"],
                approval=approval,
                run_id=state["run_id"],
                idempotency_key=idempotency_key,
                actor=state.get("reviewed_by") or "Support Manager",
            )
            dt = int((time.perf_counter() - t0) * 1000)
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="execute_approved_sandbox_action",
                event_type="tool_call",
                summary=execution.result_summary + (" (idempotent replay)" if was_dup else ""),
                payload={
                    "tool": "execute_sandbox_refund",
                    "execution_id": execution.id,
                    "status": execution.status,
                    "was_duplicate": was_dup,
                    "is_sandbox": True,
                },
                duration_ms=dt,
                increment_tool_count=True,
            )
        return {
            "execution_id": execution.id,
            "execution_status": execution.status,
            "execution_summary": execution.result_summary,
            "step_count": state.get("step_count", 0) + 1,
        }

    def draft_customer_reply(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        with session_factory() as db:
            approval = (
                db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.id == (state.get("approval_id_for_exec") or state.get("approval_request_id")),
                    ApprovalRequest.workspace_id == state["workspace_id"],
                )
                .first()
            )
            reply_text = approval.proposed_reply if approval else state.get("customer_reply", "")
            tool_save_draft_reply(
                db,
                workspace_id=state["workspace_id"],
                ticket_id=state["ticket_id"],
                draft_reply=reply_text,
            )
            dt = int((time.perf_counter() - t0) * 1000)
            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="draft_customer_reply",
                event_type="tool_call",
                summary="Saved finalized customer response draft (sandbox — no email sent).",
                payload={"tool": "save_draft_reply"},
                duration_ms=dt,
                increment_tool_count=True,
            )
        return {"customer_reply": reply_text, "step_count": state.get("step_count", 0) + 1}

    def finalize_ticket(state: AgentState) -> AgentState:
        decision = state.get("human_decision")
        exec_status = state.get("execution_status")
        with session_factory() as db:
            ticket = (
                db.query(Ticket)
                .filter(Ticket.id == state["ticket_id"], Ticket.workspace_id == state["workspace_id"])
                .first()
            )
            approval = (
                db.query(ApprovalRequest)
                .filter(ApprovalRequest.id == (state.get("approval_id_for_exec") or state.get("approval_request_id")))
                .first()
            )
            run = db.query(AgentRun).filter(AgentRun.id == state["run_id"]).first()

            if decision == "approve":
                if approval and approval.action_type == "escalate":
                    final_status = "escalated"
                elif exec_status == "blocked":
                    final_status = "escalated"
                else:
                    final_status = "resolved"
            elif decision == "reject":
                final_status = "rejected"
            elif decision == "escalate":
                final_status = "escalated"
            else:
                final_status = "awaiting_approval"

            if ticket:
                ticket.status = final_status
                if final_status in {"resolved", "rejected"}:
                    ticket.resolved_at = utcnow()
                if state.get("execution_summary"):
                    ticket.resolution_summary = state["execution_summary"]
                elif state.get("reviewer_note"):
                    ticket.resolution_summary = f"Human decision: {decision}. Note: {state['reviewer_note']}"

            if run:
                run.status = "completed" if decision in {"approve", "reject", "escalate"} else "awaiting_approval"
                run.ended_at = utcnow()
                if run.started_at:
                    started = run.started_at
                    now = utcnow()
                    if started.tzinfo is None:
                        from datetime import UTC
                        started = started.replace(tzinfo=UTC)
                    run.duration_ms = int((now - started).total_seconds() * 1000)

            _record_event(
                db,
                workspace_id=state["workspace_id"],
                run_id=state["run_id"],
                ticket_id=state["ticket_id"],
                node_name="finalize_ticket",
                event_type="resume" if decision else "node_end",
                summary=f"Workflow finalized with ticket status '{final_status}' (decision={decision}).",
                payload={"final_status": final_status, "decision": decision},
            )
            langfuse_tracer.record_event(
                trace_id=state["trace_id"],
                name="workflow_finalized",
                metadata={"final_status": final_status, "decision": decision},
            )

        return {"final_ticket_status": final_status, "step_count": state.get("step_count", 0) + 1}

    builder = StateGraph(AgentState)
    builder.add_node("validate_ticket", validate_ticket)
    builder.add_node("classify_ticket", classify_ticket)
    builder.add_node("retrieve_policy", retrieve_policy)
    builder.add_node("lookup_order", lookup_order)
    builder.add_node("evaluate_eligibility", evaluate_eligibility)
    builder.add_node("draft_proposal", draft_proposal)
    builder.add_node("validate_proposal", validate_proposal)
    builder.add_node("human_review", human_review)
    builder.add_node("execute_approved_sandbox_action", execute_approved_sandbox_action)
    builder.add_node("draft_customer_reply", draft_customer_reply)
    builder.add_node("finalize_ticket", finalize_ticket)

    builder.add_edge(START, "validate_ticket")
    builder.add_edge("validate_ticket", "classify_ticket")
    builder.add_edge("classify_ticket", "retrieve_policy")
    builder.add_edge("retrieve_policy", "lookup_order")
    builder.add_edge("lookup_order", "evaluate_eligibility")
    builder.add_edge("evaluate_eligibility", "draft_proposal")
    builder.add_edge("draft_proposal", "validate_proposal")
    builder.add_edge("validate_proposal", "human_review")
    builder.add_conditional_edges(
        "human_review",
        route_after_human,
        {
            "execute_approved_sandbox_action": "execute_approved_sandbox_action",
            "finalize_ticket": "finalize_ticket",
        },
    )
    builder.add_edge("execute_approved_sandbox_action", "draft_customer_reply")
    builder.add_edge("draft_customer_reply", "finalize_ticket")
    builder.add_edge("finalize_ticket", END)

    checkpointer = SQLAlchemyCheckpointSaver(session_factory)
    return builder.compile(checkpointer=checkpointer)


def resume_graph_with_decision(
    session_factory: sessionmaker[Session],
    *,
    thread_id: str,
    decision: str,
    approval_id: str,
    reviewer_note: str | None = None,
    reviewed_by: str = "Support Manager",
) -> dict[str, Any]:
    graph = build_agent_graph(session_factory)
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(
        Command(
            resume={
                "decision": decision,
                "approval_id": approval_id,
                "reviewer_note": reviewer_note,
                "reviewed_by": reviewed_by,
            }
        ),
        config=config,
    )
    return dict(result)
