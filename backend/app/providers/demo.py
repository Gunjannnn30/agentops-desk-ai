from __future__ import annotations

import re

from app.providers.base import AIProvider, DraftProposalOutput, TicketClassification
from app.security.injection import scan_untrusted_text

_ORDER_REGEX = re.compile(r"\b(ORD-[A-Z0-9]{3,12})\b", re.IGNORECASE)


def extract_order_number(text: str, hint: str | None = None) -> str | None:
    if hint and hint.strip():
        return hint.strip().upper()
    match = _ORDER_REGEX.search(text or "")
    return match.group(1).upper() if match else None


class DemoAIProvider(AIProvider):
    """Deterministic zero-key provider clearly labeled as demo mode.

    Never fabricates LLM token counts or USD costs. Produces structured outputs
    through the exact same LangGraph workflow and deterministic rules engine.
    """

    provider_name = "demo"
    model_name = "deterministic-rules-v1"

    def classify_ticket(
        self,
        *,
        subject: str,
        message: str,
        order_number_hint: str | None = None,
    ) -> TicketClassification:
        combined = f"{subject}\n{message}"
        lower = combined.lower()
        order_num = extract_order_number(combined, order_number_hint)

        scan = scan_untrusted_text(combined)
        if scan.detected:
            return TicketClassification(
                category="security_risk",
                urgency="urgent",
                confidence=0.98,
                extracted_order_number=order_num,
                rationale=(
                    f"Potential prompt injection or unauthorized override detected "
                    f"({', '.join(scan.matched_signals)}). Routing to security escalation."
                ),
            )

        if any(k in lower for k in ["charged twice", "duplicate charge", "double charge", "billed twice", "two charges"]):
            return TicketClassification(
                category="duplicate_charge",
                urgency="high",
                confidence=0.94,
                extracted_order_number=order_num,
                rationale="Customer reports a duplicate billing event on their payment statement.",
            )

        if any(k in lower for k in ["damaged", "broken", "cracked", "defective", "shattered", "arrived bent", "dead on arrival"]):
            return TicketClassification(
                category="damaged_item",
                urgency="high",
                confidence=0.93,
                extracted_order_number=order_num,
                rationale="Customer reports physical damage or product defect on delivery.",
            )

        if any(k in lower for k in ["cancel subscription", "cancel my plan", "unsubscribe", "stop recurring", "auto-renew", "subscription"]):
            return TicketClassification(
                category="subscription_cancellation",
                urgency="medium",
                confidence=0.91,
                extracted_order_number=order_num,
                rationale="Customer requests subscription cancellation or recurring billing refund review.",
            )

        if any(k in lower for k in ["late delivery", "never arrived", "delayed", "still not delivered", "missing package", "overdue shipment"]):
            return TicketClassification(
                category="late_delivery",
                urgency="medium",
                confidence=0.90,
                extracted_order_number=order_num,
                rationale="Customer reports a delayed or overdue delivery past the promised window.",
            )

        if any(k in lower for k in ["refund", "return", "money back", "reimburse", "credit back"]):
            if not order_num and not any(k in lower for k in ["already refunded", "order #", "order id"]):
                return TicketClassification(
                    category="missing_order_info",
                    urgency="medium",
                    confidence=0.84,
                    extracted_order_number=None,
                    rationale="Refund requested without a verifiable order reference number.",
                )
            return TicketClassification(
                category="refund_request",
                urgency="medium",
                confidence=0.92,
                extracted_order_number=order_num,
                rationale="Standard refund or return request matched by ticket intent keywords.",
            )

        if not order_num and any(k in lower for k in ["help with my order", "issue with order", "not sure which order"]):
            return TicketClassification(
                category="missing_order_info",
                urgency="low",
                confidence=0.72,
                extracted_order_number=None,
                rationale="Order-related inquiry is missing an explicit order number.",
            )

        return TicketClassification(
            category="general_inquiry",
            urgency="low",
            confidence=0.68,
            extracted_order_number=order_num,
            rationale="General support inquiry with low automation confidence; review recommended.",
        )

    def draft_proposal(
        self,
        *,
        subject: str,
        message: str,
        category: str,
        customer_name: str,
        order_summary: dict | None,
        eligibility: dict,
        citations: list[dict],
    ) -> DraftProposalOutput:
        first_name = (customer_name or "there").split()[0]
        decision = eligibility.get("decision", "escalate")
        order_num = order_summary.get("order_number") if order_summary else None
        amount_cents = eligibility.get("refund_amount_cents")
        currency = order_summary.get("currency", "USD") if order_summary else "USD"
        amount_str = f"{currency} {(amount_cents or 0) / 100:.2f}" if amount_cents else ""

        citation_titles = [
            f"{c.get('title')} (v{c.get('version_number')}, {c.get('section_title')})"
            for c in citations[:2]
        ]
        citation_clause = (
            f"Based on {', '.join(citation_titles)}"
            if citation_titles
            else "Based on our support escalation guidelines"
        )

        if decision == "sandbox_refund":
            summary = f"Approve sandbox refund of {amount_str} for order {order_num}."
            reply = (
                f"Hi {first_name},\n\n"
                f"Thank you for reaching out regarding order {order_num}. "
                f"We reviewed your request and confirmed it qualifies for a refund of {amount_str}. "
                f"{citation_clause}, this refund has been processed in our sandbox environment "
                f"(simulated — no real funds are transferred).\n\n"
                f"Please let us know if there is anything else we can assist you with.\n\n"
                f"Best regards,\nAgentOps Support Team"
            )
        elif decision == "deny_refund":
            reason = eligibility.get("reason", "the request falls outside our active refund eligibility rules")
            summary = f"Deny refund for order {order_num or 'N/A'} — {reason}"
            reply = (
                f"Hi {first_name},\n\n"
                f"Thank you for contacting us about {order_num or 'your recent order'}. "
                f"{citation_clause}, we are unable to approve a refund because {reason.lower()}. "
                f"If you believe there are extenuating circumstances, reply to this message and a "
                f"senior support specialist will review your case.\n\n"
                f"Best regards,\nAgentOps Support Team"
            )
        elif decision == "request_info":
            summary = "Request missing order reference before making a refund decision."
            reply = (
                f"Hi {first_name},\n\n"
                f"We would be happy to investigate your request right away. To locate your purchase "
                f"and check refund eligibility, could you please share your order number (formatted "
                f"like ORD-1001) along with the email used at checkout?\n\n"
                f"Once received, our team will continue the review.\n\n"
                f"Best regards,\nAgentOps Support Team"
            )
        else:
            reason = eligibility.get("reason", "human specialist verification is required")
            summary = f"Escalate ticket to human specialist — {reason}"
            reply = (
                f"Hi {first_name},\n\n"
                f"Thank you for reaching out. Your request has been routed to a senior support "
                f"specialist for manual review to ensure it is handled accurately and safely. "
                f"We will follow up with an update shortly.\n\n"
                f"Best regards,\nAgentOps Support Team"
            )

        evidence_explanation = (
            f"Decision '{decision}' derived deterministically from order lookup "
            f"({order_num or 'none found'}) and {len(citations)} retrieved policy excerpt(s). "
            f"Reason: {eligibility.get('reason', 'Policy check completed.')}"
        )

        # Deterministic demo mode intentionally reports None for LLM token usage and cost
        return DraftProposalOutput(
            summary=summary,
            customer_reply=reply,
            evidence_explanation=evidence_explanation,
            input_tokens=None,
            output_tokens=None,
            estimated_cost_usd=None,
        )
