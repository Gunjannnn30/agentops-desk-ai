from __future__ import annotations

# Explicit allowlist separating read-only tools from mutating tools.
# Arbitrary model-requested tool names or code/SQL execution are strictly forbidden.

READ_ONLY_TOOLS = frozenset(
    {
        "get_order",
        "get_customer_orders",
        "search_policy",
        "check_refund_eligibility",
    }
)

MUTATING_TOOLS = frozenset(
    {
        "propose_refund",
        "propose_escalation",
        "execute_sandbox_refund",
        "save_draft_reply",
    }
)

ALL_ALLOWED_TOOLS = READ_ONLY_TOOLS | MUTATING_TOOLS


def is_tool_allowed(tool_name: str) -> bool:
    return tool_name in ALL_ALLOWED_TOOLS


def requires_human_approval(tool_name: str) -> bool:
    return tool_name == "execute_sandbox_refund"
