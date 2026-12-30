from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field


class TicketClassification(BaseModel):
    category: Literal[
        "refund_request",
        "damaged_item",
        "late_delivery",
        "subscription_cancellation",
        "duplicate_charge",
        "missing_order_info",
        "general_inquiry",
        "security_risk",
    ]
    urgency: Literal["low", "medium", "high", "urgent"]
    confidence: float = Field(ge=0.0, le=1.0)
    extracted_order_number: str | None = None
    rationale: str


class DraftProposalOutput(BaseModel):
    summary: str
    customer_reply: str
    evidence_explanation: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None


class AIProvider(ABC):
    provider_name: str = "base"
    model_name: str | None = None

    @abstractmethod
    def classify_ticket(
        self,
        *,
        subject: str,
        message: str,
        order_number_hint: str | None = None,
    ) -> TicketClassification:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError
