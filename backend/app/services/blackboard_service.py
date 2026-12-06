"""3D Versioned Blackboard & Validated Write Protocol Service."""

from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Optional

from sqlalchemy import asc, delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import BlackboardSnapshot, Project


def compute_snapshot_hash(
    project_id: str,
    scope: str,
    version_number: int,
    previous_version_hash: str,
    state_payload: dict[str, Any],
    reason: str,
) -> str:
    canonical = json.dumps(
        {
            "project_id": project_id,
            "scope": scope,
            "version_number": version_number,
            "previous_version_hash": previous_version_hash,
            "state_payload": state_payload,
            "reason": reason,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class BlackboardService:
    """Manages Isolated Council Blackboards and the Central 3D Blackboard."""

    @staticmethod
    async def get_latest(
        db: AsyncSession, org_id: str, project_id: str, scope: str = "central"
    ) -> Optional[BlackboardSnapshot]:
        stmt = (
            select(BlackboardSnapshot)
            .where(
                BlackboardSnapshot.org_id == org_id,
                BlackboardSnapshot.project_id == project_id,
                BlackboardSnapshot.scope == scope,
            )
            .order_by(desc(BlackboardSnapshot.version_number))
            .limit(1)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_history(
        db: AsyncSession, org_id: str, project_id: str, scope: str = "central", limit: int = 20
    ) -> list[BlackboardSnapshot]:
        stmt = (
            select(BlackboardSnapshot)
            .where(
                BlackboardSnapshot.org_id == org_id,
                BlackboardSnapshot.project_id == project_id,
                BlackboardSnapshot.scope == scope,
            )
            .order_by(desc(BlackboardSnapshot.version_number))
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def commit_snapshot(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        scope: str,
        state_payload: dict[str, Any],
        requesting_council: str,
        validating_orchestrator_id: str,
        committed_by_agent: str,
        reason: str,
        expected_version: Optional[int] = None,
    ) -> BlackboardSnapshot:
        """
        Commit a new 3D versioned snapshot.
        For Central Blackboard ('central'), enforces the Validated Write Protocol:
        only 'Central Memory Maintenance & Update Agent' may commit after
        'High-Level Orchestration Agent' validation.
        """
        if scope == "central":
            if committed_by_agent != "Central Memory Maintenance & Update Agent":
                raise PermissionError(
                    "Validated Write Protocol violation: only Central Memory Maintenance & Update Agent can commit to Central Blackboard."
                )
            if not validating_orchestrator_id or not reason.strip():
                raise ValueError("Central Blackboard commits require orchestrator validation ID and reason.")

        latest = await BlackboardService.get_latest(db, org_id, project_id, scope)
        current_version = latest.version_number if latest else 0

        if expected_version is not None and expected_version != current_version:
            raise ValueError(
                f"Optimistic concurrency conflict: expected version {expected_version}, current is {current_version}."
            )

        next_version = current_version + 1
        prev_hash = latest.version_hash if latest else "GENESIS"
        merged_state = dict(latest.state_payload) if latest else {}
        merged_state.update(state_payload)

        version_hash = compute_snapshot_hash(
            project_id=project_id,
            scope=scope,
            version_number=next_version,
            previous_version_hash=prev_hash,
            state_payload=merged_state,
            reason=reason,
        )

        snapshot = BlackboardSnapshot(
            org_id=org_id,
            project_id=project_id,
            scope=scope,
            version_number=next_version,
            version_hash=version_hash,
            previous_version_hash=prev_hash,
            requesting_council=requesting_council,
            validating_orchestrator_id=validating_orchestrator_id,
            committed_by_agent=committed_by_agent,
            reason=reason,
            state_payload=merged_state,
            created_at=datetime.now(timezone.utc),
        )
        db.add(snapshot)
        await db.flush()

        # Enforce configurable 3D retention depth
        await BlackboardService._enforce_retention(db, org_id, project_id, scope)
        return snapshot

    @staticmethod
    async def rollback(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        scope: str,
        target_version: int,
        validating_orchestrator_id: str,
        reason: str,
    ) -> BlackboardSnapshot:
        """Controlled rollback by committing a new version restoring target_version's state."""
        stmt = select(BlackboardSnapshot).where(
            BlackboardSnapshot.org_id == org_id,
            BlackboardSnapshot.project_id == project_id,
            BlackboardSnapshot.scope == scope,
            BlackboardSnapshot.version_number == target_version,
        )
        res = await db.execute(stmt)
        target = res.scalar_one_or_none()
        if not target:
            raise ValueError(f"Target version {target_version} not found for scope '{scope}'.")

        latest = await BlackboardService.get_latest(db, org_id, project_id, scope)
        next_version = (latest.version_number if latest else 0) + 1
        prev_hash = latest.version_hash if latest else "GENESIS"

        rollback_reason = f"Rollback to v{target_version}: {reason}"
        version_hash = compute_snapshot_hash(
            project_id=project_id,
            scope=scope,
            version_number=next_version,
            previous_version_hash=prev_hash,
            state_payload=target.state_payload,
            reason=rollback_reason,
        )
        snapshot = BlackboardSnapshot(
            org_id=org_id,
            project_id=project_id,
            scope=scope,
            version_number=next_version,
            version_hash=version_hash,
            previous_version_hash=prev_hash,
            requesting_council="system_rollback",
            validating_orchestrator_id=validating_orchestrator_id,
            committed_by_agent="Central Memory Maintenance & Update Agent"
            if scope == "central"
            else f"{scope}_local_orchestrator",
            reason=rollback_reason,
            state_payload=dict(target.state_payload),
        )
        db.add(snapshot)
        await db.flush()
        return snapshot

    @staticmethod
    async def _enforce_retention(
        db: AsyncSession, org_id: str, project_id: str, scope: str
    ) -> None:
        settings = get_settings()
        proj_res = await db.execute(select(Project).where(Project.id == project_id, Project.org_id == org_id))
        proj = proj_res.scalar_one_or_none()
        retention = proj.blackboard_retention_depth if proj else settings.DEFAULT_BLACKBOARD_RETENTION
        if scope in ("auditor", "release_readiness"):
            retention = max(retention, settings.AUDIT_BLACKBOARD_RETENTION)

        stmt = (
            select(BlackboardSnapshot.id)
            .where(
                BlackboardSnapshot.org_id == org_id,
                BlackboardSnapshot.project_id == project_id,
                BlackboardSnapshot.scope == scope,
            )
            .order_by(desc(BlackboardSnapshot.version_number))
        )
        all_ids = list((await db.execute(stmt)).scalars().all())
        if len(all_ids) > retention:
            to_delete = all_ids[retention:]
            await db.execute(delete(BlackboardSnapshot).where(BlackboardSnapshot.id.in_(to_delete)))
