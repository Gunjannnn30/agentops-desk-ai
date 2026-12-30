from __future__ import annotations

import math
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import asc, desc, or_, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, get_db
from app.models.entities import (
    AgentEvent,
    AgentRun,
    ApprovalRequest,
    AuditEvent,
    Customer,
    PolicyChunk,
    PolicyDocument,
    PolicyVersion,
    Ticket,
)
from app.providers.factory import get_ai_provider
from app.schemas.api import (
    AgentEventOut,
    AgentRunDetailOut,
    AgentRunOut,
    AnalyticsResponse,
    ApprovalActionRequest,
    ApprovalRequestOut,
    DashboardResponse,
    DemoSessionResponse,
    EscalateRequest,
    EvaluationCaseOut,
    EvaluationOverviewResponse,
    EvaluationResultOut,
    EvaluationRunRequest,
    EvaluationRunSummaryOut,
    HealthResponse,
    PolicyCreateRequest,
    PolicyDocumentOut,
    PolicySearchResult,
    PolicyUpdateRequest,
    ReadyResponse,
    RejectRequest,
    ReviseRequest,
    TicketCreateRequest,
    TicketDetailResponse,
    TicketListResponse,
)
from app.security.auth import (
    get_current_session_context,
    rate_limiter,
    set_session_cookies,
)
from app.services.analytics import build_analytics, build_dashboard
from app.services.eval_service import run_evaluation_suite, sync_eval_cases_to_db
from app.services.retrieval import content_sha256, reindex_policy_version, search_policies
from app.services.ticket_service import (
    _to_approval_out,
    _to_ticket_summary,
    approve_proposal,
    create_ticket,
    escalate_ticket,
    get_ticket_detail,
    reject_proposal,
    revise_proposal,
    run_ticket_investigation,
)
from app.services.workspace import create_demo_session, reset_workspace_demo_data

root_router = APIRouter()
api_router = APIRouter(prefix="/api/v1")


def _slugify(title: str) -> str:
    import re

    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:72] or "policy"


def _rate_limit(request: Request) -> None:
    settings = get_settings()
    if settings.app_env == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.check(client_ip, settings.rate_limit_per_minute):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment and try again.",
        )


@root_router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version="1.0.0",
        ai_provider=settings.ai_provider,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )


@root_router.get("/ready", response_model=ReadyResponse, tags=["Health"])
def readiness_check(db: Session = Depends(get_db)) -> ReadyResponse:
    settings = get_settings()
    db.execute(text("SELECT 1"))
    return ReadyResponse(
        status="ready",
        database="connected",
        langgraph_checkpointer="sql_persistent",
        ai_provider=settings.ai_provider,
        langfuse_enabled=settings.langfuse_enabled,
    )


# ─── Demo Session ─────────────────────────────────────────────────────────────


@api_router.post("/demo/session", response_model=DemoSessionResponse, tags=["Demo Session"])
def start_demo_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> DemoSessionResponse:
    _rate_limit(request)
    # Reuse existing valid session cookie when present to keep state across reloads
    settings = get_settings()
    existing_token = request.cookies.get(settings.session_cookie_name)
    if existing_token:
        from app.models.entities import DemoSession, Workspace
        from app.security.auth import verify_session_token

        payload = verify_session_token(existing_token)
        if payload:
            ses = (
                db.query(DemoSession)
                .filter(
                    DemoSession.id == payload["sid"],
                    DemoSession.workspace_id == payload["wid"],
                    DemoSession.is_active.is_(True),
                )
                .first()
            )
            if ses:
                ws = db.query(Workspace).filter(Workspace.id == ses.workspace_id).first()
                if ws:
                    provider = get_ai_provider()
                    set_session_cookies(
                        response,
                        session_id=ses.id,
                        workspace_id=ws.id,
                        csrf_token=ses.csrf_token,
                    )
                    return DemoSessionResponse(
                        session_id=ses.id,
                        workspace_id=ws.id,
                        workspace_name=ws.name,
                        display_name=ses.display_name,
                        role=ses.role,
                        csrf_token=ses.csrf_token,
                        ai_provider=provider.provider_name,
                        ai_model=provider.model_name,
                        is_demo=True,
                        expires_at=ses.expires_at,
                    )

    ses, ws = create_demo_session(db)
    provider = get_ai_provider()
    set_session_cookies(
        response, session_id=ses.id, workspace_id=ws.id, csrf_token=ses.csrf_token
    )
    return DemoSessionResponse(
        session_id=ses.id,
        workspace_id=ws.id,
        workspace_name=ws.name,
        display_name=ses.display_name,
        role=ses.role,
        csrf_token=ses.csrf_token,
        ai_provider=provider.provider_name,
        ai_model=provider.model_name,
        is_demo=True,
        expires_at=ses.expires_at,
    )


@api_router.get("/demo/session", response_model=DemoSessionResponse, tags=["Demo Session"])
def get_demo_session(ctx: dict = Depends(get_current_session_context)) -> DemoSessionResponse:
    ses = ctx["session"]
    ws = ctx["workspace"]
    provider = get_ai_provider()
    return DemoSessionResponse(
        session_id=ses.id,
        workspace_id=ws.id,
        workspace_name=ws.name,
        display_name=ses.display_name,
        role=ses.role,
        csrf_token=ses.csrf_token,
        ai_provider=provider.provider_name,
        ai_model=provider.model_name,
        is_demo=ws.is_demo,
        expires_at=ses.expires_at,
    )


@api_router.post("/demo/reset", tags=["Demo Session"])
def reset_demo(
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> dict:
    reset_workspace_demo_data(db, ctx["workspace"])
    return {"status": "reset", "workspace_id": ctx["workspace"].id}


# ─── Dashboard & Analytics ────────────────────────────────────────────────────


@api_router.get("/dashboard", response_model=DashboardResponse, tags=["Dashboard"])
def get_dashboard(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> DashboardResponse:
    return build_dashboard(db, workspace_id=ctx["workspace"].id, days=days)


@api_router.get("/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
def get_analytics(
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> AnalyticsResponse:
    return build_analytics(db, workspace_id=ctx["workspace"].id)


# ─── Tickets ──────────────────────────────────────────────────────────────────


@api_router.get("/tickets", response_model=TicketListResponse, tags=["Tickets"])
def list_tickets(
    search: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    sort: str = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> TicketListResponse:
    q = db.query(Ticket).filter(Ticket.workspace_id == ctx["workspace"].id)
    if search:
        term = f"%{search.strip()}%"
        q = q.outerjoin(Customer, Ticket.customer_id == Customer.id).filter(
            or_(
                Ticket.ticket_number.ilike(term),
                Ticket.subject.ilike(term),
                Ticket.order_number_ref.ilike(term),
                Customer.name.ilike(term),
            )
        )
    if status_filter and status_filter != "all":
        q = q.filter(Ticket.status == status_filter)
    if category and category != "all":
        q = q.filter(Ticket.category == category)
    if priority and priority != "all":
        q = q.filter(Ticket.priority == priority)

    if sort == "oldest":
        q = q.order_by(asc(Ticket.created_at))
    elif sort == "priority":
        q = q.order_by(desc(Ticket.security_flagged), desc(Ticket.created_at))
    else:
        q = q.order_by(desc(Ticket.created_at))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return TicketListResponse(
        items=[_to_ticket_summary(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@api_router.post("/tickets", response_model=TicketDetailResponse, status_code=status.HTTP_201_CREATED, tags=["Tickets"])
def create_ticket_endpoint(
    payload: TicketCreateRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> TicketDetailResponse:
    ticket = create_ticket(
        db,
        workspace_id=ctx["workspace"].id,
        payload=payload,
        actor=ctx["session"].display_name,
    )
    return get_ticket_detail(db, workspace_id=ctx["workspace"].id, ticket_id=ticket.id)


@api_router.get("/tickets/{ticket_id}", response_model=TicketDetailResponse, tags=["Tickets"])
def get_ticket_endpoint(
    ticket_id: str,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> TicketDetailResponse:
    return get_ticket_detail(db, workspace_id=ctx["workspace"].id, ticket_id=ticket_id)


@api_router.post("/tickets/{ticket_id}/investigate", response_model=AgentRunDetailOut, tags=["Agent"])
def investigate_ticket_endpoint(
    ticket_id: str,
    request: Request,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> AgentRunDetailOut:
    _rate_limit(request)
    run = run_ticket_investigation(
        db,
        SessionLocal,
        workspace_id=ctx["workspace"].id,
        ticket_id=ticket_id,
        actor=ctx["session"].display_name,
    )
    events = (
        db.query(AgentEvent)
        .filter(AgentEvent.run_id == run.id)
        .order_by(AgentEvent.seq.asc())
        .all()
    )
    return AgentRunDetailOut(
        **AgentRunOut.model_validate(run).model_dump(),
        events=[AgentEventOut.model_validate(e) for e in events],
    )


@api_router.post("/tickets/{ticket_id}/escalate", response_model=TicketDetailResponse, tags=["Tickets"])
def escalate_ticket_endpoint(
    ticket_id: str,
    payload: EscalateRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> TicketDetailResponse:
    escalate_ticket(
        db,
        workspace_id=ctx["workspace"].id,
        ticket_id=ticket_id,
        reason=payload.reason,
        actor=ctx["session"].display_name,
    )
    return get_ticket_detail(db, workspace_id=ctx["workspace"].id, ticket_id=ticket_id)


# ─── Approvals ────────────────────────────────────────────────────────────────


@api_router.get("/approvals", response_model=list[ApprovalRequestOut], tags=["Approvals"])
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> list[ApprovalRequestOut]:
    q = db.query(ApprovalRequest).filter(ApprovalRequest.workspace_id == ctx["workspace"].id)
    if status_filter and status_filter != "all":
        q = q.filter(ApprovalRequest.status == status_filter)
    rows = q.order_by(desc(ApprovalRequest.created_at)).all()
    return [_to_approval_out(db, r) for r in rows]


@api_router.post("/approvals/{approval_id}/approve", response_model=ApprovalRequestOut, tags=["Approvals"])
def approve_endpoint(
    approval_id: str,
    payload: ApprovalActionRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> ApprovalRequestOut:
    return approve_proposal(
        db,
        SessionLocal,
        workspace_id=ctx["workspace"].id,
        approval_id=approval_id,
        payload=payload,
        actor=ctx["session"].display_name,
    )


@api_router.post("/approvals/{approval_id}/reject", response_model=ApprovalRequestOut, tags=["Approvals"])
def reject_endpoint(
    approval_id: str,
    payload: RejectRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> ApprovalRequestOut:
    return reject_proposal(
        db,
        SessionLocal,
        workspace_id=ctx["workspace"].id,
        approval_id=approval_id,
        payload=payload,
        actor=ctx["session"].display_name,
    )


@api_router.post("/approvals/{approval_id}/revise", response_model=ApprovalRequestOut, tags=["Approvals"])
def revise_endpoint(
    approval_id: str,
    payload: ReviseRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> ApprovalRequestOut:
    return revise_proposal(
        db,
        workspace_id=ctx["workspace"].id,
        approval_id=approval_id,
        payload=payload,
        actor=ctx["session"].display_name,
    )


# ─── Agent Runs ───────────────────────────────────────────────────────────────


@api_router.get("/agent-runs", response_model=list[AgentRunOut], tags=["Agent Runs"])
def list_agent_runs(
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> list[AgentRunOut]:
    rows = (
        db.query(AgentRun)
        .filter(AgentRun.workspace_id == ctx["workspace"].id)
        .order_by(desc(AgentRun.started_at))
        .limit(100)
        .all()
    )
    return [AgentRunOut.model_validate(r) for r in rows]


@api_router.get("/agent-runs/{run_id}", response_model=AgentRunDetailOut, tags=["Agent Runs"])
def get_agent_run(
    run_id: str,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> AgentRunDetailOut:
    run = (
        db.query(AgentRun)
        .filter(AgentRun.id == run_id, AgentRun.workspace_id == ctx["workspace"].id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found.")
    events = (
        db.query(AgentEvent)
        .filter(AgentEvent.run_id == run.id)
        .order_by(AgentEvent.seq.asc())
        .all()
    )
    return AgentRunDetailOut(
        **AgentRunOut.model_validate(run).model_dump(),
        events=[AgentEventOut.model_validate(e) for e in events],
    )


# ─── Knowledge Base / Policies ────────────────────────────────────────────────


def _serialize_policy(db: Session, doc: PolicyDocument) -> PolicyDocumentOut:
    ver = (
        db.query(PolicyVersion)
        .filter(
            PolicyVersion.policy_document_id == doc.id,
            PolicyVersion.version_number == doc.current_version_number,
        )
        .first()
    )
    chunk_count = (
        db.query(PolicyChunk).filter(PolicyChunk.policy_version_id == ver.id).count()
        if ver
        else 0
    )
    return PolicyDocumentOut(
        id=doc.id,
        slug=doc.slug,
        title=doc.title,
        category=doc.category,
        is_active=doc.is_active,
        current_version_number=doc.current_version_number,
        content=ver.content if ver else "",
        content_hash=ver.content_hash if ver else "",
        chunk_count=chunk_count,
        updated_at=doc.updated_at,
        created_at=doc.created_at,
    )


@api_router.get("/policies", response_model=list[PolicyDocumentOut], tags=["Policies"])
def list_policies(
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> list[PolicyDocumentOut]:
    docs = (
        db.query(PolicyDocument)
        .filter(PolicyDocument.workspace_id == ctx["workspace"].id)
        .order_by(desc(PolicyDocument.updated_at))
        .all()
    )
    return [_serialize_policy(db, d) for d in docs]


@api_router.get("/policies/search", response_model=list[PolicySearchResult], tags=["Policies"])
def search_policies_endpoint(
    q: str = Query(..., min_length=2, max_length=240),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> list[PolicySearchResult]:
    matches = search_policies(
        db, workspace_id=ctx["workspace"].id, query=q, category=category, top_k=5
    )
    return [PolicySearchResult(**m) for m in matches]


@api_router.post("/policies", response_model=PolicyDocumentOut, status_code=status.HTTP_201_CREATED, tags=["Policies"])
def create_policy(
    payload: PolicyCreateRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> PolicyDocumentOut:
    ws_id = ctx["workspace"].id
    base_slug = _slugify(payload.title)
    slug = base_slug
    idx = 2
    while (
        db.query(PolicyDocument)
        .filter(PolicyDocument.workspace_id == ws_id, PolicyDocument.slug == slug)
        .first()
    ):
        slug = f"{base_slug}-{idx}"
        idx += 1

    doc = PolicyDocument(
        workspace_id=ws_id,
        slug=slug,
        title=payload.title.strip(),
        category=payload.category.strip().lower(),
        is_active=True,
        current_version_number=1,
    )
    db.add(doc)
    db.flush()

    ver = PolicyVersion(
        workspace_id=ws_id,
        policy_document_id=doc.id,
        version_number=1,
        content=payload.content.strip(),
        change_summary=payload.change_summary,
        content_hash=content_sha256(payload.content),
    )
    db.add(ver)
    db.flush()
    reindex_policy_version(db, doc, ver)
    db.add(
        AuditEvent(
            workspace_id=ws_id,
            actor=ctx["session"].display_name,
            action="policy_created",
            resource_type="policy",
            resource_id=doc.slug,
            summary=f"Created policy '{doc.title}' (v1).",
        )
    )
    db.commit()
    db.refresh(doc)
    return _serialize_policy(db, doc)


@api_router.get("/policies/{policy_id}", response_model=PolicyDocumentOut, tags=["Policies"])
def get_policy(
    policy_id: str,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> PolicyDocumentOut:
    doc = (
        db.query(PolicyDocument)
        .filter(PolicyDocument.id == policy_id, PolicyDocument.workspace_id == ctx["workspace"].id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    return _serialize_policy(db, doc)


@api_router.patch("/policies/{policy_id}", response_model=PolicyDocumentOut, tags=["Policies"])
def update_policy(
    policy_id: str,
    payload: PolicyUpdateRequest,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> PolicyDocumentOut:
    doc = (
        db.query(PolicyDocument)
        .filter(PolicyDocument.id == policy_id, PolicyDocument.workspace_id == ctx["workspace"].id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.category is not None:
        doc.category = payload.category.strip().lower()
    if payload.is_active is not None:
        doc.is_active = payload.is_active

    if payload.content is not None:
        next_ver_num = doc.current_version_number + 1
        doc.current_version_number = next_ver_num
        ver = PolicyVersion(
            workspace_id=ctx["workspace"].id,
            policy_document_id=doc.id,
            version_number=next_ver_num,
            content=payload.content.strip(),
            change_summary=payload.change_summary,
            content_hash=content_sha256(payload.content),
        )
        db.add(ver)
        db.flush()
        reindex_policy_version(db, doc, ver)

    db.add(
        AuditEvent(
            workspace_id=ctx["workspace"].id,
            actor=ctx["session"].display_name,
            action="policy_updated",
            resource_type="policy",
            resource_id=doc.slug,
            summary=f"Updated policy '{doc.title}' (v{doc.current_version_number}, active={doc.is_active}).",
        )
    )
    db.commit()
    db.refresh(doc)
    return _serialize_policy(db, doc)


@api_router.post("/policies/{policy_id}/reindex", response_model=PolicyDocumentOut, tags=["Policies"])
def reindex_policy(
    policy_id: str,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> PolicyDocumentOut:
    doc = (
        db.query(PolicyDocument)
        .filter(PolicyDocument.id == policy_id, PolicyDocument.workspace_id == ctx["workspace"].id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    ver = (
        db.query(PolicyVersion)
        .filter(
            PolicyVersion.policy_document_id == doc.id,
            PolicyVersion.version_number == doc.current_version_number,
        )
        .first()
    )
    if ver:
        reindex_policy_version(db, doc, ver)
        db.commit()
    return _serialize_policy(db, doc)


# ─── Evaluations ──────────────────────────────────────────────────────────────


@api_router.get("/evaluations", response_model=EvaluationOverviewResponse, tags=["Evaluations"])
def get_evaluations(
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> EvaluationOverviewResponse:
    from app.models.entities import EvaluationCase, EvaluationResult, EvaluationRun

    sync_eval_cases_to_db(db)
    runs = db.query(EvaluationRun).order_by(desc(EvaluationRun.created_at)).limit(20).all()
    latest = runs[0] if runs else None
    latest_results = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.evaluation_run_id == latest.id)
        .order_by(asc(EvaluationResult.case_key))
        .all()
        if latest
        else []
    )
    cases = db.query(EvaluationCase).order_by(asc(EvaluationCase.case_key)).all()
    return EvaluationOverviewResponse(
        latest_run=EvaluationRunSummaryOut.model_validate(latest) if latest else None,
        runs=[EvaluationRunSummaryOut.model_validate(r) for r in runs],
        latest_results=[EvaluationResultOut.model_validate(r) for r in latest_results],
        cases=[EvaluationCaseOut.model_validate(c) for c in cases],
    )


@api_router.get("/evaluations/public-summary", tags=["Evaluations"])
def get_public_eval_summary(db: Session = Depends(get_db)) -> dict:
    """Public read-only latest measured evaluation summary for the landing page."""
    from app.models.entities import EvaluationRun

    latest = db.query(EvaluationRun).order_by(desc(EvaluationRun.created_at)).first()
    if not latest:
        return {"available": False}
    return {
        "available": True,
        "dataset_version": latest.dataset_version,
        "provider": latest.provider,
        "model": latest.model,
        "mode": latest.mode,
        "total_cases": latest.total_cases,
        "passed_cases": latest.passed_cases,
        "metrics": latest.metrics,
        "created_at": latest.created_at.isoformat(),
    }


@api_router.post("/evaluations/run", response_model=EvaluationRunSummaryOut, tags=["Evaluations"])
def trigger_evaluation_run(
    payload: EvaluationRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: dict = Depends(get_current_session_context),
) -> EvaluationRunSummaryOut:
    _rate_limit(request)
    run = run_evaluation_suite(db, workspace_id=ctx["workspace"].id, mode=payload.mode)
    return EvaluationRunSummaryOut.model_validate(run)
