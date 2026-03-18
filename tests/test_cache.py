"""Tests for cache manager."""
import pytest

from arm.cache.cache_manager import CacheManager


@pytest.fixture
def cache_manager():
    """Create cache manager instance."""
    return CacheManager()


@pytest.mark.asyncio
async def test_cache_initialization(cache_manager):
    """Test cache manager initialization."""
    assert cache_manager.enabled is True
    assert cache_manager.response_ttl > 0
    assert cache_manager.evidence_ttl > 0


@pytest.mark.asyncio
async def test_cache_key_generation(cache_manager):
    """Test cache key generation."""
    key1 = cache_manager._generate_key("test", "data1")
    key2 = cache_manager._generate_key("test", "data2")
    key3 = cache_manager._generate_key("test", "data1")

    assert key1.startswith("arm:test:")
    assert key1 != key2
    assert key1 == key3  # Same data should produce same key


@pytest.mark.asyncio
async def test_cache_set_get(cache_manager):
    """Test cache set and get operations."""
    await cache_manager.connect()

    try:
        # Test set and get
        await cache_manager.set("test:key1", {"value": "test123"})
        result = await cache_manager.get("test:key1")

        assert result == {"value": "test123"}

        # Test delete
        await cache_manager.delete("test:key1")
        result = await cache_manager.get("test:key1")
        assert result is None

    finally:
        await cache_manager.disconnect()


@pytest.mark.asyncio
async def test_cache_response_caching(cache_manager):
    """Test response caching."""
    await cache_manager.connect()

    try:
        query = "Test query"
        response = "Test response"
        result = {"confidence": 0.9, "status": "verified"}

        # Cache response
        await cache_manager.set_response(query, response, result)

        # Retrieve cached response
        cached = await cache_manager.get_response(query, response)
        assert cached == result

    finally:
        await cache_manager.disconnect()


@pytest.mark.asyncio
async def test_cache_evidence_caching(cache_manager):
    """Test evidence caching."""
    await cache_manager.connect()

    try:
        claim_text = "Test claim"
        evidence = [
            {"source": "wikipedia", "content": "Evidence 1", "reliability_score": 0.9},
            {"source": "vector_db", "content": "Evidence 2", "reliability_score": 0.8},
        ]

        # Cache evidence
        await cache_manager.set_evidence(claim_text, evidence)

        # Retrieve cached evidence
        cached = await cache_manager.get_evidence(claim_text)
        assert len(cached) == 2
        assert cached[0]["source"] == "wikipedia"

    finally:
        await cache_manager.disconnect()


@pytest.mark.asyncio
async def test_cache_stats(cache_manager):
    """Test cache statistics."""
    await cache_manager.connect()

    try:
        stats = await cache_manager.get_stats()
        assert "enabled" in stats
        assert "keys" in stats

    finally:
        await cache_manager.disconnect()


@pytest.mark.asyncio
async def test_cache_without_redis():
    """Test cache gracefully handles missing Redis."""
    # Create cache manager with invalid Redis URL
    manager = CacheManager()
    manager.redis_url = "redis://invalid:6379/0"

    await manager.connect()

    # Should be disabled after failed connection
    assert manager.enabled is False

    # Operations should return None/False without errors
    result = await manager.get("test:key")
    assert result is None

    success = await manager.set("test:key", {"value": "test"})
    assert success is False


@pytest.mark.asyncio
async def test_cache_ttl(cache_manager):
    """Test cache TTL functionality."""
    await cache_manager.connect()

    try:
        # Set with custom TTL
        await cache_manager.set("test:ttl", {"value": "test"}, ttl=2)

        # Should exist immediately
        result = await cache_manager.get("test:ttl")
        assert result == {"value": "test"}

    finally:
        await cache_manager.disconnect()
