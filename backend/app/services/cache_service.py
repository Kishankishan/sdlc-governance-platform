"""Tenant-aware Report Cache with Redis + in-memory TTL fallback (<100ms)."""

import json
import time
from typing import Any, Optional

from app.core.config import get_settings


class CacheService:
    """Caches governance reports with tenant-scoped keys and version-aware invalidation."""

    _local_cache: dict[str, tuple[float, str]] = {}
    _redis_client = None

    @classmethod
    def _get_redis(cls):
        settings = get_settings()
        if not settings.REDIS_URL:
            return None
        if cls._redis_client is None:
            try:
                import redis.asyncio as aioredis
                cls._redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            except Exception:
                return None
        return cls._redis_client

    @staticmethod
    def build_key(org_id: str, project_id: str, report_type: str, bb_version: int = 0) -> str:
        return f"tenant:{org_id}:proj:{project_id}:report:{report_type}:v{bb_version}"

    @classmethod
    async def get(cls, key: str) -> Optional[dict[str, Any]]:
        client = cls._get_redis()
        if client is not None:
            try:
                val = await client.get(key)
                if val:
                    return json.loads(val)
            except Exception:
                pass

        entry = cls._local_cache.get(key)
        if entry:
            expires_at, payload = entry
            if time.time() < expires_at:
                return json.loads(payload)
            cls._local_cache.pop(key, None)
        return None

    @classmethod
    async def set(cls, key: str, value: dict[str, Any], ttl_seconds: int = 300) -> None:
        serialized = json.dumps(value, default=str)
        client = cls._get_redis()
        if client is not None:
            try:
                await client.set(key, serialized, ex=ttl_seconds)
                return
            except Exception:
                pass

        cls._local_cache[key] = (time.time() + ttl_seconds, serialized)

    @classmethod
    async def invalidate_project(cls, org_id: str, project_id: str) -> None:
        prefix = f"tenant:{org_id}:proj:{project_id}:"
        for k in list(cls._local_cache.keys()):
            if k.startswith(prefix):
                cls._local_cache.pop(k, None)
        client = cls._get_redis()
        if client is not None:
            try:
                async for key in client.scan_iter(match=f"{prefix}*"):
                    await client.delete(key)
            except Exception:
                pass
