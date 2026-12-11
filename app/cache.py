import hashlib
import os

import redis.asyncio as aioredis

REDIS_URL = os.getenv("REDIS_URL")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true" and bool(REDIS_URL)
CACHE_TTL = int(os.getenv("CACHE_TTL", "86400"))

redis_client = aioredis.from_url(REDIS_URL, decode_responses=True) if CACHE_ENABLED else None


def _cache_key(message: str) -> str:
    digest = hashlib.sha256(message.strip().lower().encode()).hexdigest()
    return f"travel:plan:{digest}"


async def get_cached_plan(message: str) -> str | None:
    if not redis_client:
        return None
    try:
        return await redis_client.get(_cache_key(message))
    except Exception:
        return None


async def set_cached_plan(message: str, plan: str) -> None:
    if not redis_client or not plan:
        return
    try:
        await redis_client.set(_cache_key(message), plan, ex=CACHE_TTL)
    except Exception:
        pass
