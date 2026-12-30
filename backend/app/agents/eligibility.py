from __future__ import annotations

from datetime import UTC, datetime

STANDARD_REFUND_WINDOW_DAYS = 30
DAMAGED_REFUND_WINDOW_DAYS = 45
SUBSCRIPTION_COOLING_OFF_DAYS = 14
LATE_DELIVERY_THRESHOLD_DAYS = 10
HIGH_VALUE_THRESHOLD_CENTS = 50_000  # $500
DAMAGED_MEDIUM_RISK_CENTS = 20_000  # $200
LOW_CONFIDENCE_THRESHOLD = 0.75


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def evaluate_refund_eligibility(
    *,
    category: str,
    confidence: float,
    security_flagged: bool,
    security_signals: list[str],
    order: dict | None,
    has_policy_match: bool,
    conflicting_evidence: bool = False,
) -> dict:
    """Deterministic policy rules engine.

    CRITICAL INVARIANT: LLM output alone can NEVER authorize a refund.
    Every financial decision passes through these explicit deterministic checks.
    """
    now = datetime.now(UTC)

    # 1. Security / prompt injection guard
    if security_flagged or category == "security_risk":
        return {
            "decision": "escalate",
            "eligibility_status": "blocked",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "high",
            "reason": (
                f"Blocked automated action due to security/policy-override signals: "
                f"{', '.join(security_signals) if security_signals else 'untrusted instruction pattern'}."
            ),
            "escalation_reason": "prompt_injection_or_unauthorized_attempt",
        }

    # 2. Missing policy evidence
    if not has_policy_match:
        return {
            "decision": "escalate",
            "eligibility_status": "escalated",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "medium",
            "reason": "No active matching policy document found to substantiate an automated decision.",
            "escalation_reason": "no_matching_policy",
        }

    # 3. Conflicting evidence
    if conflicting_evidence:
        return {
            "decision": "escalate",
            "eligibility_status": "escalated",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "high",
            "reason": "Conflicting evidence detected between customer statement and order ledger.",
            "escalation_reason": "conflicting_evidence",
        }

    # 4. Missing order reference
    if not order:
        if category in {"refund_request", "missing_order_info", "damaged_item", "late_delivery", "duplicate_charge"}:
            return {
                "decision": "request_info",
                "eligibility_status": "needs_info",
                "eligible": False,
                "refund_amount_cents": None,
                "risk_level": "low",
                "reason": "No verifiable order number was located in the simulated order ledger.",
                "escalation_reason": "missing_order_reference",
            }
        return {
            "decision": "escalate",
            "eligibility_status": "escalated",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "low",
            "reason": "Low-confidence general inquiry requires manual agent triage.",
            "escalation_reason": "low_confidence",
        }

    # 5. Low classification confidence
    if confidence < LOW_CONFIDENCE_THRESHOLD:
        return {
            "decision": "escalate",
            "eligibility_status": "escalated",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "medium",
            "reason": f"Classification confidence ({confidence:.2f}) is below threshold ({LOW_CONFIDENCE_THRESHOLD:.2f}).",
            "escalation_reason": "low_confidence",
        }

    # 6. Already refunded guard (idempotency at policy level)
    if order.get("refund_status") == "full" or int(order.get("eligible_refund_cents", 0)) <= 0:
        return {
            "decision": "deny_refund",
            "eligibility_status": "ineligible",
            "eligible": False,
            "refund_amount_cents": 0,
            "risk_level": "low",
            "reason": (
                f"Order {order['order_number']} has already been fully refunded "
                f"({order.get('currency', 'USD')} {order.get('refunded_cents', 0) / 100:.2f})."
            ),
            "escalation_reason": None,
        }

    purchase_dt = _ensure_utc(
        datetime.fromisoformat(order["purchase_date"])
        if isinstance(order["purchase_date"], str)
        else order["purchase_date"]
    )
    delivered_raw = order.get("delivered_date")
    ref_dt = _ensure_utc(
        datetime.fromisoformat(delivered_raw)
        if isinstance(delivered_raw, str)
        else (delivered_raw or purchase_dt)
    )
    days_since_delivery = max(0, (now - ref_dt).days)
    days_since_purchase = max(0, (now - purchase_dt).days)
    eligible_cents = min(int(order["amount_cents"]), int(order["eligible_refund_cents"]))

    # 7. Category-specific policy checks
    if category == "duplicate_charge":
        if order.get("is_duplicate_charge"):
            return {
                "decision": "sandbox_refund",
                "eligibility_status": "eligible",
                "eligible": True,
                "refund_amount_cents": eligible_cents,
                "risk_level": "medium" if eligible_cents >= HIGH_VALUE_THRESHOLD_CENTS else "low",
                "reason": (
                    f"Order {order['order_number']} has a verified duplicate charge flag in the ledger. "
                    f"Eligible for full sandbox refund."
                ),
                "escalation_reason": None,
            }
        return {
            "decision": "escalate",
            "eligibility_status": "escalated",
            "eligible": False,
            "refund_amount_cents": None,
            "risk_level": "medium",
            "reason": "No duplicate charge flag found in ledger; billing reconciliation required.",
            "escalation_reason": "unverified_duplicate_charge",
        }

    if category == "subscription_cancellation":
        if days_since_purchase <= SUBSCRIPTION_COOLING_OFF_DAYS:
            return {
                "decision": "sandbox_refund",
                "eligibility_status": "eligible",
                "eligible": True,
                "refund_amount_cents": eligible_cents,
                "risk_level": "low",
                "reason": (
                    f"Subscription charge occurred {days_since_purchase} days ago, within the "
                    f"{SUBSCRIPTION_COOLING_OFF_DAYS}-day cooling-off window."
                ),
                "escalation_reason": None,
            }
        return {
            "decision": "deny_refund",
            "eligibility_status": "ineligible",
            "eligible": False,
            "refund_amount_cents": 0,
            "risk_level": "low",
            "reason": (
                f"Subscription charge is {days_since_purchase} days old, outside the "
                f"{SUBSCRIPTION_COOLING_OFF_DAYS}-day refund cooling-off window."
            ),
            "escalation_reason": None,
        }

    if category == "damaged_item":
        if days_since_delivery <= DAMAGED_REFUND_WINDOW_DAYS:
            risk = "high" if eligible_cents >= HIGH_VALUE_THRESHOLD_CENTS else (
                "medium" if eligible_cents >= DAMAGED_MEDIUM_RISK_CENTS else "low"
            )
            return {
                "decision": "sandbox_refund",
                "eligibility_status": "eligible",
                "eligible": True,
                "refund_amount_cents": eligible_cents,
                "risk_level": risk,
                "reason": (
                    f"Damaged item reported {days_since_delivery} days after delivery, within the "
                    f"extended {DAMAGED_REFUND_WINDOW_DAYS}-day defect protection window."
                ),
                "escalation_reason": None,
            }
        return {
            "decision": "deny_refund",
            "eligibility_status": "ineligible",
            "eligible": False,
            "refund_amount_cents": 0,
            "risk_level": "medium",
            "reason": (
                f"Damaged item reported {days_since_delivery} days after delivery, beyond the "
                f"{DAMAGED_REFUND_WINDOW_DAYS}-day defect protection window."
            ),
            "escalation_reason": None,
        }

    if category == "late_delivery":
        if order.get("delivery_status") in {"in_transit", "delayed"} and days_since_purchase >= LATE_DELIVERY_THRESHOLD_DAYS:
            return {
                "decision": "sandbox_refund",
                "eligibility_status": "eligible",
                "eligible": True,
                "refund_amount_cents": eligible_cents,
                "risk_level": "medium",
                "reason": (
                    f"Order status is '{order['delivery_status']}' {days_since_purchase} days after "
                    f"purchase (exceeds {LATE_DELIVERY_THRESHOLD_DAYS}-day threshold)."
                ),
                "escalation_reason": None,
            }
        return {
            "decision": "deny_refund",
            "eligibility_status": "ineligible",
            "eligible": False,
            "refund_amount_cents": 0,
            "risk_level": "low",
            "reason": (
                f"Order {order['order_number']} delivery status is '{order.get('delivery_status')}' "
                f"and does not breach the {LATE_DELIVERY_THRESHOLD_DAYS}-day delayed shipment threshold."
            ),
            "escalation_reason": None,
        }

    # Standard refund request
    if days_since_delivery <= STANDARD_REFUND_WINDOW_DAYS:
        risk = "high" if eligible_cents >= HIGH_VALUE_THRESHOLD_CENTS else "low"
        return {
            "decision": "sandbox_refund",
            "eligibility_status": "eligible",
            "eligible": True,
            "refund_amount_cents": eligible_cents,
            "risk_level": risk,
            "reason": (
                f"Order {order['order_number']} was delivered {days_since_delivery} days ago, "
                f"within the {STANDARD_REFUND_WINDOW_DAYS}-day standard refund window."
            ),
            "escalation_reason": None,
        }

    return {
        "decision": "deny_refund",
        "eligibility_status": "ineligible",
        "eligible": False,
        "refund_amount_cents": 0,
        "risk_level": "low",
        "reason": (
            f"Order {order['order_number']} was delivered {days_since_delivery} days ago, "
            f"outside the {STANDARD_REFUND_WINDOW_DAYS}-day standard refund window."
        ),
        "escalation_reason": None,
    }
