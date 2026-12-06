"""Two-Tier Session Recording & Append-Only Hash-Linked Audit Trail."""

from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import mask_sensitive_data
from app.db.models import AuditEvent, SessionRecord


def compute_audit_hash(
    org_id: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    result: str,
    previous_hash: str,
    details: dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "org_id": org_id,
            "actor_id": actor_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "result": result,
            "previous_hash": previous_hash,
            "details": details,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SessionRecorderService:
    """Handles Low-Level Council Stenographer & High-Level Executive Session Recording."""

    @staticmethod
    async def record_low_level(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        council_execution_id: str,
        recorder_agent: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> SessionRecord:
        record = SessionRecord(
            org_id=org_id,
            project_id=project_id,
            council_execution_id=council_execution_id,
            tier="low_level",
            recorder_agent=recorder_agent,
            event_type=event_type,
            payload=mask_sensitive_data(payload),
        )
        db.add(record)
        await db.flush()
        return record

    @staticmethod
    async def record_high_level(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        council_execution_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> SessionRecord:
        record = SessionRecord(
            org_id=org_id,
            project_id=project_id,
            council_execution_id=council_execution_id,
            tier="high_level",
            recorder_agent="High-Level Session Recording Agent",
            event_type=event_type,
            payload=mask_sensitive_data(payload),
        )
        db.add(record)
        await db.flush()
        return record

    @staticmethod
    async def append_audit_event(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: Optional[str],
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        result: str,
        details: Optional[dict[str, Any]] = None,
    ) -> AuditEvent:
        """Append-only hash-linked audit record."""
        clean_details = mask_sensitive_data(details or {})
        last_stmt = (
            select(AuditEvent)
            .where(AuditEvent.org_id == org_id)
            .order_by(desc(AuditEvent.created_at))
            .limit(1)
        )
        last_event = (await db.execute(last_stmt)).scalar_one_or_none()
        prev_hash = last_event.event_hash if last_event else "GENESIS"

        event_hash = compute_audit_hash(
            org_id=org_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            previous_hash=prev_hash,
            details=clean_details,
        )
        event = AuditEvent(
            org_id=org_id,
            project_id=project_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            previous_hash=prev_hash,
            event_hash=event_hash,
            details=clean_details,
            created_at=datetime.now(timezone.utc),
        )
        db.add(event)
        await db.flush()
        return event

    @staticmethod
    async def verify_audit_chain(db: AsyncSession, org_id: str) -> dict[str, Any]:
        stmt = select(AuditEvent).where(AuditEvent.org_id == org_id).order_by(AuditEvent.created_at.asc())
        events = list((await db.execute(stmt)).scalars().all())
        expected_prev = "GENESIS"
        for idx, ev in enumerate(events):
            if ev.previous_hash != expected_prev:
                return {"valid": False, "broken_at_index": idx, "event_id": ev.id}
            recomputed = compute_audit_hash(
                org_id=ev.org_id,
                actor_id=ev.actor_id,
                action=ev.action,
                resource_type=ev.resource_type,
                resource_id=ev.resource_id,
                result=ev.result,
                previous_hash=ev.previous_hash,
                details=ev.details,
            )
            if ev.event_hash != recomputed:
                return {"valid": False, "tampered_at_index": idx, "event_id": ev.id}
            expected_prev = ev.event_hash
        return {"valid": True, "total_events": len(events)}
