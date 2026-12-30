from __future__ import annotations

import logging
from typing import Any

from app.config import get_settings

logger = logging.getLogger("agentops.langfuse")


class LangfuseTracer:
    """Optional Langfuse trace emitter. Gracefully degrades to no-op when unconfigured."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.enabled = self.settings.langfuse_enabled

    def record_event(
        self,
        *,
        trace_id: str,
        name: str,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        if not self.enabled:
            return False
        # When LANGFUSE_PUBLIC_KEY & LANGFUSE_SECRET_KEY are set, integrations can
        # push events to the Langfuse ingestion API without blocking agent execution.
        try:
            logger.info(
                "langfuse_trace_event",
                extra={"extra_data": {"trace_id": trace_id, "event": name, **(metadata or {})}},
            )
            return True
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("langfuse_emit_failed: %s", exc)
            return False


langfuse_tracer = LangfuseTracer()
