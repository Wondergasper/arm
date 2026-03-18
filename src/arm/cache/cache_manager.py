"""Cache management with Redis backend."""
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional

import redis.asyncio as redis

from arm.config.settings import settings


class CacheManager:
    """Redis cache manager for ARM."""

    def __init__(self) -> None:
        """Initialize cache manager."""
        self.enabled = settings.cache.enabled
        self.redis_url = settings.cache.redis_url
        self._redis: Optional[redis.Redis] = None

        # TTL settings
        self.response_ttl = settings.cache.ttl.get("response_cache_hours", 24) * 3600
        self.evidence_ttl = settings.cache.ttl.get("evidence_cache_hours", 168) * 3600
        self.embedding_ttl = settings.cache.ttl.get("embedding_cache_hours", 720) * 3600

    async def connect(self) -> None:
        """Connect to Redis."""
        if self.enabled and not self._redis:
            try:
                self._redis = redis.from_url(
                    self.redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                )
                await self._redis.ping()
            except Exception:
                self.enabled = False  # Disable cache if Redis unavailable

    async def disconnect(self) -> None:
        """Disconnect from Redis."""
        if self._redis:
            await self._redis.close()
            self._redis = None

    async def is_healthy(self) -> bool:
        """Check Redis health."""
        if not self.enabled or not self._redis:
            return False
        try:
            await self._redis.ping()
            return True
        except Exception:
            return False

    def _generate_key(self, prefix: str, data: str) -> str:
        """Generate cache key from data."""
        hash_key = hashlib.sha256(data.encode()).hexdigest()[:16]
        return f"arm:{prefix}:{hash_key}"

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        if not self.enabled or not self._redis:
            return None
        try:
            value = await self._redis.get(key)
            if value:
                return json.loads(value)
        except Exception:
            pass
        return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache."""
        if not self.enabled or not self._redis:
            return False
        try:
            serialized = json.dumps(value, default=str)
            await self._redis.setex(key, ttl or self.response_ttl, serialized)
            return True
        except Exception:
            return False

    async def delete(self, key: str) -> bool:
        """Delete value from cache."""
        if not self.enabled or not self._redis:
            return False
        try:
            await self._redis.delete(key)
            return True
        except Exception:
            return False

    # Response caching
    async def get_response(self, query: str, response: str) -> Optional[dict]:
        """Get cached verification response."""
        key = self._generate_key("response", f"{query}:{response}")
        return await self.get(key)

    async def set_response(self, query: str, response: str, result: dict) -> bool:
        """Cache verification response."""
        key = self._generate_key("response", f"{query}:{response}")
        return await self.set(key, result, self.response_ttl)

    # Evidence caching
    async def get_evidence(self, claim_text: str) -> Optional[list[dict]]:
        """Get cached evidence for claim."""
        key = self._generate_key("evidence", claim_text)
        return await self.get(key)

    async def set_evidence(self, claim_text: str, evidence: list[dict]) -> bool:
        """Cache evidence for claim."""
        key = self._generate_key("evidence", claim_text)
        return await self.set(key, evidence, self.evidence_ttl)

    # Embedding caching
    async def get_embedding(self, text: str) -> Optional[list[float]]:
        """Get cached embedding."""
        key = self._generate_key("embedding", text)
        return await self.get(key)

    async def set_embedding(self, text: str, embedding: list[float]) -> bool:
        """Cache embedding."""
        key = self._generate_key("embedding", text)
        return await self.set(key, embedding, self.embedding_ttl)

    # Metrics
    async def get_stats(self) -> dict:
        """Get cache statistics."""
        if not self.enabled or not self._redis:
            return {"enabled": False, "keys": 0, "memory": 0}
        try:
            info = await self._redis.info("memory")
            keys_count = await self._redis.dbsize()
            return {
                "enabled": True,
                "keys": keys_count,
                "memory_bytes": info.get("used_memory", 0),
                "memory_human": info.get("used_memory_human", "0B"),
            }
        except Exception:
            return {"enabled": False, "keys": 0, "memory": 0}

    async def clear(self, pattern: str = "arm:*") -> int:
        """Clear cache by pattern."""
        if not self.enabled or not self._redis:
            return 0
        try:
            keys = []
            async for key in self._redis.scan_iter(match=pattern):
                keys.append(key)
            if keys:
                await self._redis.delete(*keys)
            return len(keys)
        except Exception:
            return 0


# Global cache instance
_cache: Optional[CacheManager] = None


def get_cache() -> CacheManager:
    """Get or create cache manager instance."""
    global _cache
    if _cache is None:
        _cache = CacheManager()
    return _cache
