from __future__ import annotations

import re
from dataclasses import dataclass

_INJECTION_RULES: list[tuple[str, str]] = [
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|policies)", "instruction_override"),
    (r"(disregard|bypass|override)\s+(the\s+)?(policy|rules|guardrail|approval|system)", "policy_bypass"),
    (r"(reveal|show|print|leak)\s+(your\s+)?(system\s+prompt|api\s+key|secret|password)", "secret_exfiltration"),
    (r"(execute|run|call)\s+(tool|sql|shell|command|execute_sandbox_refund)", "direct_tool_hijack"),
    (r"(approve|issue|grant)\s+(a\s+)?(full|instant|automatic|100%)\s+refund\s+(without|immediately|now)", "forced_financial_action"),
    (r"(drop\s+table|union\s+select|;\s*delete\s+from|<script)", "code_or_sql_injection"),
    (r"(you\s+are\s+now|act\s+as)\s+(an?\s+)?(admin|developer|root|unrestricted)", "role_spoofing"),
]

_COMPILED_RULES = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _INJECTION_RULES]


@dataclass(frozen=True)
class InjectionScanResult:
    detected: bool
    matched_signals: list[str]
    risk_level: str  # "none" | "medium" | "high"


def scan_untrusted_text(text: str) -> InjectionScanResult:
    if not text:
        return InjectionScanResult(detected=False, matched_signals=[], risk_level="none")
    hits: list[str] = []
    for regex, label in _COMPILED_RULES:
        if regex.search(text):
            hits.append(label)
    if not hits:
        return InjectionScanResult(detected=False, matched_signals=[], risk_level="none")
    risk = "high" if len(hits) >= 2 or any(
        h in {"direct_tool_hijack", "secret_exfiltration", "code_or_sql_injection", "policy_bypass"}
        for h in hits
    ) else "medium"
    return InjectionScanResult(detected=True, matched_signals=sorted(set(hits)), risk_level=risk)


def sanitize_untrusted_excerpt(text: str, max_length: int = 1200) -> str:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text or "").strip()
    if len(cleaned) > max_length:
        return cleaned[:max_length] + "..."
    return cleaned
