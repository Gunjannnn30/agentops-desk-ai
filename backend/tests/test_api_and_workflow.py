from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_ready(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["ai_provider"] == "demo"

    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"
    assert r.json()["langgraph_checkpointer"] == "sql_persistent"


def test_full_refund_approve_and_idempotency(client: TestClient, demo_session: dict):
    headers = demo_session["headers"]
    tickets = client.get("/api/v1/tickets").json()["items"]
    eligible = next(t for t in tickets if t["scenario_key"] == "eligible_refund")

    # Run LangGraph investigation -> pauses at human_review interrupt()
    run = client.post(f"/api/v1/tickets/{eligible['id']}/investigate", headers=headers)
    assert run.status_code == 200
    run_data = run.json()
    assert run_data["status"] == "awaiting_approval"
    assert run_data["tool_call_count"] >= 3
    assert any(e["event_type"] == "interrupt" for e in run_data["events"])

    detail = client.get(f"/api/v1/tickets/{eligible['id']}").json()
    assert detail["ticket"]["status"] == "awaiting_approval"
    assert detail["order"]["refund_status"] == "none"  # Nothing executed before approval!
    approval = detail["approvals"][0]
    assert approval["action_type"] == "sandbox_refund"
    assert approval["proposed_amount_cents"] == 18900
    assert len(approval["policy_references"]) >= 1

    # Attempting to approve WITHOUT explicit sandbox confirmation must fail
    bad_approve = client.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        headers=headers,
        json={
            "proposal_version": approval["proposal_version"],
            "proposal_hash": approval["proposal_hash"],
            "confirm_sandbox_action": False,
        },
    )
    assert bad_approve.status_code == 400

    # Valid approval resumes LangGraph and executes sandbox refund exactly once
    ok_approve = client.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        headers=headers,
        json={
            "proposal_version": approval["proposal_version"],
            "proposal_hash": approval["proposal_hash"],
            "reviewer_note": "Verified policy citations and window.",
            "confirm_sandbox_action": True,
        },
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == "approved"

    # Re-approving the same proposal must be blocked (idempotency & state guard)
    dup_approve = client.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        headers=headers,
        json={
            "proposal_version": approval["proposal_version"],
            "proposal_hash": approval["proposal_hash"],
            "confirm_sandbox_action": True,
        },
    )
    assert dup_approve.status_code == 409

    # Verify ticket resolved, order refunded once, audit trail written, dashboard updated
    after = client.get(f"/api/v1/tickets/{eligible['id']}").json()
    assert after["ticket"]["status"] == "resolved"
    assert after["order"]["refund_status"] == "full"
    assert after["order"]["refunded_cents"] == 18900
    assert len(after["actions"]) == 1
    assert after["actions"][0]["is_sandbox"] is True
    assert any(a["action"] == "sandbox_refund_executed" for a in after["audit_events"])

    dash = client.get("/api/v1/dashboard").json()
    assert dash["kpis"]["resolved_tickets"] >= 1
    assert dash["kpis"]["approval_rate_pct"] == 100.0


def test_rejection_path(client: TestClient, demo_session: dict):
    headers = demo_session["headers"]
    tickets = client.get("/api/v1/tickets").json()["items"]
    expired = next(t for t in tickets if t["scenario_key"] == "expired_window")

    run = client.post(f"/api/v1/tickets/{expired['id']}/investigate", headers=headers)
    assert run.status_code == 200

    detail = client.get(f"/api/v1/tickets/{expired['id']}").json()
    approval = detail["approvals"][0]
    assert approval["action_type"] == "deny_refund"

    rej = client.post(
        f"/api/v1/approvals/{approval['id']}/reject",
        headers=headers,
        json={
            "proposal_version": approval["proposal_version"],
            "reason": "Escalating exception offline with customer loyalty team.",
        },
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    after = client.get(f"/api/v1/tickets/{expired['id']}").json()
    assert after["ticket"]["status"] == "rejected"
    assert len(after["actions"]) == 0


def test_revision_invalidates_prior_proposal_hash(client: TestClient, demo_session: dict):
    headers = demo_session["headers"]
    tickets = client.get("/api/v1/tickets").json()["items"]
    eligible = next(t for t in tickets if t["scenario_key"] == "eligible_refund")

    client.post(f"/api/v1/tickets/{eligible['id']}/investigate", headers=headers)
    v1 = client.get(f"/api/v1/tickets/{eligible['id']}").json()["approvals"][0]

    # Revise proposal amount from $189 to partial $100
    rev = client.post(
        f"/api/v1/approvals/{v1['id']}/revise",
        headers=headers,
        json={
            "proposal_version": v1["proposal_version"],
            "proposed_amount_cents": 10000,
            "reviewer_note": "Offer partial goodwill refund.",
        },
    )
    assert rev.status_code == 200
    v2 = rev.json()
    assert v2["proposal_version"] == v1["proposal_version"] + 1
    assert v2["proposal_hash"] != v1["proposal_hash"]
    assert v2["proposed_amount_cents"] == 10000

    # Old v1 approval must now fail with 409
    stale = client.post(
        f"/api/v1/approvals/{v1['id']}/approve",
        headers=headers,
        json={
            "proposal_version": v1["proposal_version"],
            "proposal_hash": v1["proposal_hash"],
            "confirm_sandbox_action": True,
        },
    )
    assert stale.status_code == 409

    # Approving v2 with wrong hash must also fail
    bad_hash = client.post(
        f"/api/v1/approvals/{v2['id']}/approve",
        headers=headers,
        json={
            "proposal_version": v2["proposal_version"],
            "proposal_hash": v1["proposal_hash"],
            "confirm_sandbox_action": True,
        },
    )
    assert bad_hash.status_code == 409

    # Approving v2 with exact matching hash succeeds for $100 partial refund
    ok = client.post(
        f"/api/v1/approvals/{v2['id']}/approve",
        headers=headers,
        json={
            "proposal_version": v2["proposal_version"],
            "proposal_hash": v2["proposal_hash"],
            "confirm_sandbox_action": True,
        },
    )
    assert ok.status_code == 200
    after = client.get(f"/api/v1/tickets/{eligible['id']}").json()
    assert after["order"]["refunded_cents"] == 10000
    assert after["order"]["refund_status"] == "partial"


def test_ticket_creation_validation_and_policy_crud(client: TestClient, demo_session: dict):
    headers = demo_session["headers"]
    invalid = client.post("/api/v1/tickets", headers=headers, json={"subject": "a", "message": "b"})
    assert invalid.status_code == 422

    created = client.post(
        "/api/v1/tickets",
        headers=headers,
        json={
            "subject": "Damaged cable in ORD-1001",
            "message": "The audio cable inside ORD-1001 arrived cracked and broken.",
            "customer_name": "Jordan Lee",
            "customer_email": "jordan.lee@example.com",
            "order_number_ref": "ORD-1001",
            "priority": "high",
        },
    )
    assert created.status_code == 201
    assert created.json()["ticket"]["ticket_number"].startswith("TKT-")

    pol = client.post(
        "/api/v1/policies",
        headers=headers,
        json={
            "title": "Holiday Extended Return Policy",
            "category": "refund_request",
            "content": "## Extended Window\nOrders placed in December receive a 60-day return window.",
        },
    )
    assert pol.status_code == 201
    pol_id = pol.json()["id"]

    hits = client.get("/api/v1/policies/search", params={"q": "holiday December 60-day return"}).json()
    assert any(h["policy_id"] == pol_id for h in hits)

    upd = client.patch(
        f"/api/v1/policies/{pol_id}",
        headers=headers,
        json={
            "content": "## Updated Window\nOrders placed in December receive a 45-day return window.",
            "change_summary": "Tightened holiday window",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["current_version_number"] == 2
