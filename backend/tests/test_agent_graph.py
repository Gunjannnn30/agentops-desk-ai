from __future__ import annotations

from app.agents.graph import build_agent_graph
from app.models.entities import LangGraphCheckpoint
from app.services.workspace import create_demo_session
from tests.conftest import TestSessionLocal


def test_langgraph_checkpoint_persists_across_recompilation():
    """Verify real durable checkpointing survives graph rebuild (simulating server restart)."""
    from app.models.entities import Ticket

    with TestSessionLocal() as db:
        _, ws = create_demo_session(db)
        ticket = db.query(Ticket).filter(Ticket.workspace_id == ws.id, Ticket.scenario_key == "eligible_refund").first()
        assert ticket is not None

        # Run initial investigation via API-equivalent service using TestSessionLocal
        from app.services.ticket_service import run_ticket_investigation

        run = run_ticket_investigation(
            db, TestSessionLocal, workspace_id=ws.id, ticket_id=ticket.id, actor="Tester"
        )
        thread_id = run.thread_id
        assert run.status == "awaiting_approval"

        # Confirm checkpoint row exists in SQL DB
        ckpts = db.query(LangGraphCheckpoint).filter(LangGraphCheckpoint.thread_id == thread_id).all()
        assert len(ckpts) >= 1

    # Rebuild a brand-new compiled graph instance (simulates process restart)
    rebuilt = build_agent_graph(TestSessionLocal)
    state_snap = rebuilt.get_state({"configurable": {"thread_id": thread_id}})
    assert state_snap is not None
    assert state_snap.values["ticket_id"] == ticket.id
    assert len(state_snap.next) > 0  # Paused right at human_review!
