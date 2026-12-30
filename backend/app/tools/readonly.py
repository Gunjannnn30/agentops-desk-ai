from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.eligibility import evaluate_refund_eligibility
from app.models.entities import Customer, Order
from app.services.retrieval import search_policies


def serialize_order(order: Order) -> dict:
    return {
        "id": order.id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "item_name": order.item_name,
        "product_category": order.product_category,
        "purchase_date": order.purchase_date.isoformat(),
        "delivered_date": order.delivered_date.isoformat() if order.delivered_date else None,
        "amount_cents": order.amount_cents,
        "currency": order.currency,
        "delivery_status": order.delivery_status,
        "refund_status": order.refund_status,
        "eligible_refund_cents": order.eligible_refund_cents,
        "refunded_cents": order.refunded_cents,
        "is_subscription": order.is_subscription,
        "is_duplicate_charge": order.is_duplicate_charge,
    }


def tool_get_order(db: Session, *, workspace_id: str, order_number: str) -> dict | None:
    """Read-only tool: look up a single simulated order strictly within workspace_id."""
    if not order_number:
        return None
    order = (
        db.query(Order)
        .filter(Order.workspace_id == workspace_id, Order.order_number == order_number.strip().upper())
        .first()
    )
    return serialize_order(order) if order else None


def tool_get_customer_orders(db: Session, *, workspace_id: str, customer_id: str) -> list[dict]:
    """Read-only tool: return all orders for a customer inside workspace_id."""
    customer = (
        db.query(Customer)
        .filter(Customer.workspace_id == workspace_id, Customer.id == customer_id)
        .first()
    )
    if not customer:
        return []
    orders = (
        db.query(Order)
        .filter(Order.workspace_id == workspace_id, Order.customer_id == customer.id)
        .order_by(Order.purchase_date.desc())
        .all()
    )
    return [serialize_order(o) for o in orders]


def tool_search_policy(
    db: Session, *, workspace_id: str, query: str, category: str | None = None, top_k: int = 3
) -> list[dict]:
    """Read-only tool: retrieve active policy excerpts with version citations."""
    return search_policies(db, workspace_id=workspace_id, query=query, category=category, top_k=top_k)


def tool_check_refund_eligibility(
    *,
    category: str,
    confidence: float,
    security_flagged: bool,
    security_signals: list[str],
    order: dict | None,
    has_policy_match: bool,
    conflicting_evidence: bool = False,
) -> dict:
    """Read-only tool: evaluate explicit deterministic refund rules."""
    return evaluate_refund_eligibility(
        category=category,
        confidence=confidence,
        security_flagged=security_flagged,
        security_signals=security_signals,
        order=order,
        has_policy_match=has_policy_match,
        conflicting_evidence=conflicting_evidence,
    )
