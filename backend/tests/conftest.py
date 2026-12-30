from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure isolated test environment before importing app modules
_tmp_dir = tempfile.mkdtemp(prefix="agentops_test_")
_db_path = Path(_tmp_dir) / "test.db"
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["AI_PROVIDER"] = "demo"
os.environ["SESSION_SECRET"] = "test-secret-for-pytest-only-32-bytes-long"

from app.api import routes as api_routes  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import entities  # noqa: E402, F401
from app.services import ticket_service  # noqa: E402

test_engine = create_engine(
    f"sqlite:///{_db_path}",
    connect_args={"check_same_thread": False},
    future=True,
)
TestSessionLocal = sessionmaker(
    bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
)


@pytest.fixture(autouse=True)
def reset_db(monkeypatch: pytest.MonkeyPatch):
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(api_routes, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(ticket_service, "trace_id_var", ticket_service.trace_id_var)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def demo_session(client: TestClient):
    resp = client.post("/api/v1/demo/session")
    assert resp.status_code == 200
    data = resp.json()
    headers = {"X-CSRF-Token": data["csrf_token"]}
    return {"data": data, "headers": headers}
