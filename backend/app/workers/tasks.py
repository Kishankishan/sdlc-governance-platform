"""Background Worker for Asynchronous Council Execution & Scheduled Audits."""

import asyncio
import logging

from app.agents.orchestrator import HighLevelOrchestrator
from app.db.session import AsyncSessionLocal, init_db

logger = logging.getLogger(__name__)


async def run_council_job(
    org_id: str,
    project_id: str,
    council_id: str,
    triggered_by: str,
    artifact_context: dict,
) -> str:
    async with AsyncSessionLocal() as db:
        execution = await HighLevelOrchestrator.run_council(
            db,
            org_id=org_id,
            project_id=project_id,
            council_id=council_id,
            triggered_by=triggered_by,
            artifact_context=artifact_context,
        )
        await db.commit()
        return execution.id


async def worker_loop() -> None:
    await init_db()
    logger.info("SDLC Governance Background Worker initialized and ready.")
    while True:
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(worker_loop())
