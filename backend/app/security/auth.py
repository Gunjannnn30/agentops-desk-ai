from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Depends, HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

_serializer_cache: dict[str, URLSafeTimedSerializer] = {}


def _get_serializer() -> URLSafeTimedSerializer:
    secret = get_settings().session_secret
    if secret not in _serializer_cache:
        _serializer_cache[secret] = URLSafeTimedSerializer(secret, salt="agentops-session-v1")
    return _serializer_cache[secret]


def sign_session_token(session_id: str, workspace_id: str, csrf_token: str) -> str:
    return _get_serializer().dumps({"sid": session_id, "wid": workspace_id, "csrf": csrf_token})


def verify_session_token(token: str) -> dict[str, str] | None:
    ttl_seconds = get_settings().demo_session_ttl_hours * 3600
    try:
        data = _get_serializer().loads(token, max_age=ttl_seconds)
        if not isinstance(data, dict) or not data.get("sid") or not data.get("wid"):
            return None
        return data
    except (BadSignature, SignatureExpired):
        return None


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_session_cookies(
    response: Response, *, session_id: str, workspace_id: str, csrf_token: str
) -> None:
    settings = get_settings()
    signed = sign_session_token(session_id, workspace_id, csrf_token)
    max_age = settings.demo_session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=signed,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,  # Readable by JS only for double-submit CSRF header
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )


def clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def compute_proposal_hash(payload: dict) -> str:
    import json

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_csrf(request: Request, session_csrf: str) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    header_token = request.headers.get("X-CSRF-Token", "")
    cookie_token = request.cookies.get(get_settings().csrf_cookie_name, "")
    # Require header token to match both signed session csrf and csrf cookie
    if not header_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing CSRF token header (X-CSRF-Token).",
        )
    if not hmac.compare_digest(header_token, session_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token.",
        )
    if cookie_token and not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF cookie mismatch.",
        )


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-key sliding-window rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit_per_minute: int) -> bool:
        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < window_start:
                q.popleft()
            if len(q) >= limit_per_minute:
                return False
            q.append(now)
            return True


rate_limiter = SlidingWindowRateLimiter()


def get_current_session_context(
    request: Request,
    db: Session = Depends(get_db),
):
    from datetime import UTC, datetime

    from app.models.entities import DemoSession, Workspace

    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active demo session. Call POST /api/v1/demo/session to start.",
        )
    payload = verify_session_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please start a new demo session.",
        )

    session_row = (
        db.query(DemoSession)
        .filter(
            DemoSession.id == payload["sid"],
            DemoSession.workspace_id == payload["wid"],
            DemoSession.is_active.is_(True),
        )
        .first()
    )
    if not session_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session not found or revoked.",
        )

    now = datetime.now(UTC)
    expires_at = session_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < now:
        session_row.is_active = False
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo session expired.",
        )

    workspace = db.query(Workspace).filter(Workspace.id == session_row.workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    # CSRF check for state-changing endpoints
    verify_csrf(request, session_row.csrf_token)

    return {"session": session_row, "workspace": workspace}
