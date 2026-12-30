from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.entities import (
    ActionExecution,
    ApprovalRequest,
    AuditEvent,
    Order,
    PolicyDocument,
    Ticket,
    utcnow,
)
from app.security.auth import compute_proposal_hash


def build_proposal_canonical_payload(
    *,
    action_type: str,
    order_number: str | None,
    proposed_amount_cents: int | None,
    currency: str,
    policy_version_snapshot: dict[str, int],
) -> dict:
    return {
        "action_type": action_type,
        "order_number": order_number or "",
        "proposed_amount_cents": proposed_amount_cents if proposed_amount_cents is not None else -1,
        "currency": currency,
        "policy_version_snapshot": dict(sorted(policy_version_snapshot.items())),
    }


def tool_propose_refund(
    db: Session,
    *,
    workspace_id: str,
    ticket_id: str,
    run_id: str,
    order_number: str | None,
    proposed_amount_cents: int | None,
    currency: str,
    eligibility_status: str,
    risk_level: str,
    reason: str,
    evidence_summary: str,
    policy_references: list[dict],
    proposed_reply: str,
    action_type: str = "sandbox_refund",
) -> ApprovalRequest:
    """Mutating tool: create a version-bound ApprovalRequest (never executes a refund)."""
    latest = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.workspace_id == workspace_id, ApprovalRequest.ticket_id == ticket_id)
        .order_by(ApprovalRequest.proposal_version.desc())
        .first()
    )
    next_version = (latest.proposal_version + 1) if latest else 1

    # Supersede any stale pending approval requests for the ticket
    if latest and latest.status == "pending":
        latest.status = "superseded"

    policy_snapshot = {
        ref["slug"]: int(ref["version_number"])
        for ref in policy_references
        if ref.get("slug") and ref.get("version_number")
    }
    proposal_hash = compute_proposal_hash(
        build_proposal_canonical_payload(
            action_type=action_type,
            order_number=order_number,
            proposed_amount_cents=proposed_amount_cents,
            currency=currency,
            policy_version_snapshot=policy_snapshot,
        )
    )

    approval = ApprovalRequest(
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        run_id=run_id,
        proposal_version=next_version,
        proposal_hash=proposal_hash,
        action_type=action_type,
        order_number=order_number,
        proposed_amount_cents=proposed_amount_cents,
        currency=currency,
        eligibility_status=eligibility_status,
        risk_level=risk_level,
        reason=reason,
        evidence_summary=evidence_summary,
        policy_references=policy_references,
        policy_version_snapshot=policy_snapshot,
        proposed_reply=proposed_reply,
        status="pending",
    )
    db.add(approval)
    db.flush()
    return approval


def tool_propose_escalation(
    db: Session,
    *,
    workspace_id: str,
    ticket_id: str,
    run_id: str,
    reason: str,
    evidence_summary: str,
    policy_references: list[dict],
    proposed_reply: str,
    risk_level: str = "high",
    eligibility_status: str = "escalated",
    order_number: str | None = None,
) -> ApprovalRequest:
    return tool_propose_refund(
        db,
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        run_id=run_id,
        order_number=order_number,
        proposed_amount_cents=None,
        currency="USD",
        eligibility_status=eligibility_status,
        risk_level=risk_level,
        reason=reason,
        evidence_summary=evidence_summary,
        policy_references=policy_references,
        proposed_reply=proposed_reply,
        action_type="escalate",
    )


def verify_policies_unchanged(
    db: Session, *, workspace_id: str, policy_version_snapshot: dict[str, int]
) -> tuple[bool, list[str]]:
    """Prevent policy edits from silently altering an already approved action."""
    drifted: list[str] = []
    for slug, approved_version in policy_version_snapshot.items():
        doc = (
            db.query(PolicyDocument)
            .filter(PolicyDocument.workspace_id == workspace_id, PolicyDocument.slug == slug)
            .first()
        )
        if not doc or not doc.is_active:
            drifted.append(f"{slug} (deactivated or removed)")
        elif doc.current_version_number != approved_version:
            drifted.append(f"{slug} (v{approved_version} -> v{doc.current_version_number})")
    return len(drifted) == 0, drifted


def tool_execute_sandbox_refund(
    db: Session,
    *,
    workspace_id: str,
    ticket_id: str,
    approval: ApprovalRequest,
    run_id: str | None,
    idempotency_key: str,
    actor: str,
) -> tuple[ActionExecution, bool]:
    """Mutating tool: execute an approved sandbox refund EXACTLY ONCE.

    Returns (ActionExecution, was_duplicate).
    Hard invariants:
    - Requires approval.status == 'approved'
    - Requires valid proposal_hash match
    - Revalidates referenced policy versions haven't drifted
    - Enforces workspace-scoped idempotency_key uniqueness
    - Prevents refunding an already-refunded order
    """
    # Check idempotency key first (safe replay)
    existing = (
        db.query(ActionExecution)
        .filter(
            ActionExecution.workspace_id == workspace_id,
            ActionExecution.idempotency_key == idempotency_key,
        )
        .first()
    )
    if existing:
        return existing, True

    if approval.status != "approved":
        blocked = ActionExecution(
            workspace_id=workspace_id,
            ticket_id=ticket_id,
            approval_request_id=approval.id,
            run_id=run_id,
            idempotency_key=f"blocked_{idempotency_key}",
            action_type=approval.action_type,
            target_order_number=approval.order_number,
            amount_cents=approval.proposed_amount_cents,
            currency=approval.currency,
            status="blocked",
            is_sandbox=True,
            result_summary="Execution blocked: approval request is not in 'approved' state.",
        )
        db.add(blocked)
        db.flush()
        return blocked, False

    if approval.action_type != "sandbox_refund":
        non_refund = ActionExecution(
            workspace_id=workspace_id,
            ticket_id=ticket_id,
            approval_request_id=approval.id,
            run_id=run_id,
            idempotency_key=idempotency_key,
            action_type=approval.action_type,
            target_order_number=approval.order_number,
            amount_cents=approval.proposed_amount_cents,
            currency=approval.currency,
            status="succeeded",
            is_sandbox=True,
            result_summary=f"Completed approved non-monetary workflow action: {approval.action_type} (sandbox).",
        )
        db.add(non_refund)
        db.flush()
        return non_refund, False

    # Revalidate policy versions before execution
    unchanged, drifted = verify_policies_unchanged(
        db, workspace_id=workspace_id, policy_version_snapshot=approval.policy_version_snapshot or {}
    )
    if not unchanged:
        raise ValueError(
            f"Policy drift detected since approval ({', '.join(drifted)}). "
            "Please re-run investigation and re-approve before executing refund."
        )

    # Revalidate canonical proposal hash
    expected_hash = compute_proposal_hash(
        build_proposal_canonical_payload(
            action_type=approval.action_type,
            order_number=approval.order_number,
            proposed_amount_cents=approval.proposed_amount_cents,
            currency=approval.currency,
            policy_version_snapshot=approval.policy_version_snapshot or {},
        )
    )
    if expected_hash != approval.proposal_hash:
        raise ValueError("Proposal integrity check failed (hash mismatch).")

    if not approval.order_number or not approval.proposed_amount_cents:
        raise ValueError("Invalid refund parameters: missing order number or amount.")

    order = (
        db.query(Order)
        .filter(Order.workspace_id == workspace_id, Order.order_number == approval.order_number)
        .first()
    )
    if not order:
        raise ValueError(f"Order {approval.order_number} not found in workspace ledger.")

    if order.refund_status == "full" or order.eligible_refund_cents <= 0:
        blocked_dup = ActionExecution(
            workspace_id=workspace_id,
            ticket_id=ticket_id,
            approval_request_id=approval.id,
            run_id=run_id,
            idempotency_key=idempotency_key,
            action_type="sandbox_refund",
            target_order_number=order.order_number,
            amount_cents=approval.proposed_amount_cents,
            currency=order.currency,
            status="blocked",
            is_sandbox=True,
            result_summary=f"Duplicate refund blocked: order {order.order_number} is already fully refunded.",
        )
        db.add(blocked_dup)
        db.flush()
        return blocked_dup, True

    refund_amount = min(int(approval.proposed_amount_cents), int(order.eligible_refund_cents))
    order.refunded_cents = int(order.refunded_cents) + refund_amount
    order.eligible_refund_cents = max(0, int(order.eligible_refund_cents) - refund_amount)
    order.refund_status = "full" if order.eligible_refund_cents == 0 else "partial"

    execution = ActionExecution(
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        approval_request_id=approval.id,
        run_id=run_id,
        idempotency_key=idempotency_key,
        action_type="sandbox_refund",
        target_order_number=order.order_number,
        amount_cents=refund_amount,
        currency=order.currency,
        status="succeeded",
        is_sandbox=True,
        result_summary=(
            f"SANDBOX REFUND EXECUTED: {order.currency} {refund_amount / 100:.2f} credited "
            f"for {order.order_number} (simulated — no real funds moved)."
        ),
        executed_at=utcnow(),
    )
    db.add(execution)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing_after = (
            db.query(ActionExecution)
            .filter(
                ActionExecution.workspace_id == workspace_id,
                ActionExecution.idempotency_key == idempotency_key,
            )
            .first()
        )
        if existing_after:
            return existing_after, True
        raise

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=ticket_id,
            actor=actor,
            action="sandbox_refund_executed",
            resource_type="order",
            resource_id=order.order_number,
            summary=(
                f"Executed simulated refund of {order.currency} {refund_amount / 100:.2f} "
                f"for {order.order_number} (idempotency={idempotency_key})."
            ),
            details={
                "approval_id": approval.id,
                "proposal_version": approval.proposal_version,
                "amount_cents": refund_amount,
                "is_sandbox": True,
            },
        )
    )
    db.flush()
    return execution, False


def tool_save_draft_reply(
    db: Session, *, workspace_id: str, ticket_id: str, draft_reply: str
) -> Ticket | None:
    ticket = (
        db.query(Ticket)
        .filter(Ticket.workspace_id == workspace_id, Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        return None
    ticket.draft_reply = draft_reply.strip()
    db.flush()
    return ticket
