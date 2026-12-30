from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import (
    ActionExecution,
    AgentEvent,
    AgentRun,
    ApprovalRequest,
    AuditEvent,
    Customer,
    DemoSession,
    LangGraphCheckpoint,
    LangGraphCheckpointWrite,
    Order,
    PolicyChunk,
    PolicyDocument,
    PolicyVersion,
    Ticket,
    Workspace,
)
from app.security.auth import generate_csrf_token
from app.services.demo_seed import seed_workspace_data


def cleanup_expired_workspaces(db: Session) -> int:
    """Remove expired isolated demo workspaces."""
    now = datetime.now(UTC)
    expired = (
        db.query(Workspace)
        .filter(Workspace.is_demo.is_(True), Workspace.expires_at.is_not(None), Workspace.expires_at < now)
        .all()
    )
    count = 0
    for ws in expired:
        _clear_workspace_checkpoints(db, ws.id)
        db.delete(ws)
        count += 1
    if count:
        db.commit()
    return count


def _clear_workspace_checkpoints(db: Session, workspace_id: str) -> None:
    runs = db.query(AgentRun.thread_id).filter(AgentRun.workspace_id == workspace_id).all()
    thread_ids = [r[0] for r in runs]
    if thread_ids:
        db.query(LangGraphCheckpointWrite).filter(
            LangGraphCheckpointWrite.thread_id.in_(thread_ids)
        ).delete(synchronize_session=False)
        db.query(LangGraphCheckpoint).filter(
            LangGraphCheckpoint.thread_id.in_(thread_ids)
        ).delete(synchronize_session=False)


def create_demo_session(db: Session) -> tuple[DemoSession, Workspace]:
    cleanup_expired_workspaces(db)
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(hours=settings.demo_session_ttl_hours)

    ws = Workspace(
        name="AgentOps Sandbox Workspace",
        mode="demo",
        is_demo=True,
        expires_at=expires_at,
    )
    db.add(ws)
    db.flush()

    session_row = DemoSession(
        workspace_id=ws.id,
        display_name="Recruiter Reviewer",
        role="support_manager",
        csrf_token=generate_csrf_token(),
        is_active=True,
        expires_at=expires_at,
    )
    db.add(session_row)
    db.commit()

    seed_workspace_data(db, ws.id)
    db.refresh(session_row)
    db.refresh(ws)
    return session_row, ws


def reset_workspace_demo_data(db: Session, workspace: Workspace) -> None:
    """Reset only the caller's isolated demo workspace back to clean seeded state."""
    _clear_workspace_checkpoints(db, workspace.id)
    db.query(AuditEvent).filter(AuditEvent.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(ActionExecution).filter(ActionExecution.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(ApprovalRequest).filter(ApprovalRequest.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(AgentEvent).filter(AgentEvent.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(AgentRun).filter(AgentRun.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(Ticket).filter(Ticket.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(Order).filter(Order.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(Customer).filter(Customer.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(PolicyChunk).filter(PolicyChunk.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(PolicyVersion).filter(PolicyVersion.workspace_id == workspace.id).delete(synchronize_session=False)
    db.query(PolicyDocument).filter(PolicyDocument.workspace_id == workspace.id).delete(synchronize_session=False)
    db.commit()

    seed_workspace_data(db, workspace.id)
