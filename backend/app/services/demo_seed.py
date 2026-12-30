from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.entities import (
    AuditEvent,
    Customer,
    Order,
    PolicyDocument,
    PolicyVersion,
    Ticket,
)
from app.seeds.policies import SEED_POLICIES
from app.seeds.scenarios import build_seed_customers_and_orders, build_seed_scenarios
from app.services.retrieval import content_sha256, reindex_policy_version


def seed_workspace_data(db: Session, workspace_id: str) -> None:
    """Seed fictional policies, customers, orders, and 7 demo scenarios for a workspace."""
    # 1. Seed policy documents + initial versions + chunks
    for pol_data in SEED_POLICIES:
        doc = PolicyDocument(
            workspace_id=workspace_id,
            slug=pol_data["slug"],
            title=pol_data["title"],
            category=pol_data["category"],
            is_active=True,
            current_version_number=1,
        )
        db.add(doc)
        db.flush()

        ver = PolicyVersion(
            workspace_id=workspace_id,
            policy_document_id=doc.id,
            version_number=1,
            content=pol_data["content"],
            change_summary="Initial fictional policy seeded for demo workspace",
            content_hash=content_sha256(pol_data["content"]),
        )
        db.add(ver)
        db.flush()
        reindex_policy_version(db, doc, ver)

    # 2. Seed fictional customers and simulated orders
    customers_seed, orders_seed = build_seed_customers_and_orders()
    cust_map: dict[str, Customer] = {}
    for c in customers_seed:
        cust = Customer(workspace_id=workspace_id, **c)
        db.add(cust)
        db.flush()
        cust_map[c["external_id"]] = cust

    for o in orders_seed:
        ext_id = o["customer_external_id"]
        order_kwargs = {k: v for k, v in o.items() if k != "customer_external_id"}
        db.add(Order(workspace_id=workspace_id, customer_id=cust_map[ext_id].id, **order_kwargs))
    db.flush()

    # 3. Seed demo scenario tickets
    now = datetime.now(UTC)
    scenarios = build_seed_scenarios()
    for idx, s in enumerate(scenarios, start=1):
        created_at = now - timedelta(hours=s["hours_ago"])
        ticket = Ticket(
            workspace_id=workspace_id,
            ticket_number=f"TKT-{1000 + idx}",
            customer_id=cust_map[s["customer_external_id"]].id,
            order_number_ref=s["order_number_ref"],
            subject=s["subject"],
            message=s["message"],
            category=s["category"],
            priority=s["priority"],
            status=s["status"],
            assigned_agent="AgentOps AI",
            scenario_key=s["scenario_key"],
            is_synthetic=True,
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(ticket)

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor="System",
            action="demo_workspace_initialized",
            resource_type="workspace",
            resource_id=workspace_id,
            summary=f"Initialized isolated demo workspace with {len(SEED_POLICIES)} policies, {len(orders_seed)} simulated orders, and {len(scenarios)} synthetic tickets.",
        )
    )
    db.commit()
