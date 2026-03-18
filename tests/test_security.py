"""Tests for authentication and security."""
import pytest
from fastapi import HTTPException, status

from arm.security.auth import (
    TokenData,
    authenticate_user,
    create_access_token,
    decode_access_token,
    get_password_hash,
    require_role,
    verify_password,
)
from arm.security.rate_limiter import RateLimiter, RateLimitMiddleware


class TestPasswordHashing:
    """Test password hashing functions."""

    def test_verify_password(self):
        """Test password verification."""
        password = "test_password123"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True
        assert verify_password("wrong_password", hashed) is False

    def test_different_hashes(self):
        """Test each hash is unique."""
        password = "same_password"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)

        assert hash1 != hash2  # Salts make them different
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestAuthToken:
    """Test JWT token operations."""

    def test_create_and_decode_token(self):
        """Test creating and decoding token."""
        data = {"sub": "testuser", "roles": ["admin", "client"]}
        token = create_access_token(data)

        assert token is not None
        assert len(token) > 0

        decoded = decode_access_token(token)
        assert decoded is not None
        assert decoded.sub == "testuser"
        assert "admin" in decoded.roles

    def test_token_expiration(self):
        """Test token expiration."""
        from datetime import timedelta

        # Create token that expires in 1 minute
        data = {"sub": "testuser"}
        token = create_access_token(data, expires_delta=timedelta(minutes=1))

        decoded = decode_access_token(token)
        assert decoded is not None

        # Check expiration is set
        assert decoded.exp is not None
        assert decoded.iat is not None

    def test_invalid_token(self):
        """Test invalid token returns None."""
        invalid_token = "invalid.token.here"
        decoded = decode_access_token(invalid_token)
        assert decoded is None

    def test_tampered_token(self):
        """Test tampered token is rejected."""
        data = {"sub": "testuser", "roles": ["client"]}
        token = create_access_token(data)

        # Tamper with token
        tampered = token[:-5] + "XXXXX"

        decoded = decode_access_token(tampered)
        assert decoded is None


class TestAuthenticateUser:
    """Test user authentication."""

    def test_authenticate_valid_user(self):
        """Test authenticating valid user."""
        # Demo users are hardcoded
        user = authenticate_user("admin", "admin123")

        assert user is not None
        assert user["username"] == "admin"
        assert "admin" in user["roles"]

    def test_authenticate_invalid_user(self):
        """Test authenticating invalid user."""
        user = authenticate_user("nonexistent", "password")
        assert user is None

    def test_authenticate_wrong_password(self):
        """Test authenticating with wrong password."""
        user = authenticate_user("admin", "wrongpassword")
        assert user is None

    def test_all_demo_users(self):
        """Test all demo users exist."""
        users = [
            ("admin", "admin123"),
            ("developer", "dev123"),
            ("client", "client123"),
        ]

        for username, password in users:
            user = authenticate_user(username, password)
            assert user is not None
            assert user["username"] == username


class TestRequireRole:
    """Test role-based access control."""

    @pytest.mark.asyncio
    async def test_role_checker_allows_access(self):
        """Test role checker allows access with correct role."""
        from fastapi import Depends

        checker = require_role("client")

        # Create mock user with required role
        user = TokenData(
            sub="testuser",
            roles=["client", "developer"],
            exp=None,
            iat=None,
        )

        # Should not raise
        result = await checker(user)
        assert result is not None

    @pytest.mark.asyncio
    async def test_role_checker_denies_access(self):
        """Test role checker denies access without required role."""
        checker = require_role("admin")

        # Create mock user without admin role
        user = TokenData(
            sub="testuser",
            roles=["client"],
            exp=None,
            iat=None,
        )

        # Should raise HTTPException
        with pytest.raises(HTTPException) as exc_info:
            await checker(user)

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN


class TestRateLimiter:
    """Test rate limiting."""

    @pytest.fixture
    def limiter(self):
        """Create rate limiter for testing."""
        return RateLimiter(requests_per_minute=5)

    def test_allows_under_limit(self, limiter):
        """Test allows requests under limit."""
        for i in range(5):
            assert limiter.is_allowed("client1") is True

    def test_blocks_over_limit(self, limiter):
        """Test blocks requests over limit."""
        # Use all allowed requests
        for _ in range(5):
            limiter.is_allowed("client1")

        # Next should be blocked
        assert limiter.is_allowed("client1") is False

    def test_different_clients_independent(self, limiter):
        """Test different clients are rate limited independently."""
        # Client 1 uses all requests
        for _ in range(5):
            limiter.is_allowed("client1")

        # Client 2 should still be allowed
        assert limiter.is_allowed("client2") is True

    def test_get_remaining(self, limiter):
        """Test getting remaining requests."""
        assert limiter.get_remaining("client1") == 5

        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        assert limiter.get_remaining("client1") == 3

    def test_window_reset(self, limiter):
        """Test window resets after time passes."""
        # Use all requests
        for _ in range(5):
            limiter.is_allowed("client1")

        assert limiter.is_allowed("client1") is False

        # Manually clear old requests (simulating time passing)
        import time
        old_requests = limiter._requests["client1"]
        limiter._requests["client1"] = [ts - 120 for ts in old_requests]  # 2 min ago

        # Should be allowed now
        assert limiter.is_allowed("client1") is True


class TestRateLimitMiddleware:
    """Test rate limit middleware."""

    @pytest.mark.asyncio
    async def test_middleware_adds_headers(self):
        """Test middleware adds rate limit headers."""
        from unittest.mock import AsyncMock, MagicMock

        limiter = RateLimiter(requests_per_minute=10)
        middleware = RateLimitMiddleware(MagicMock(), limiter=limiter)

        # Mock request
        request = MagicMock()
        request.headers = {}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"

        # Mock next handler
        response = MagicMock()
        response.headers = {}
        middleware.call_next = AsyncMock(return_value=response)

        # Call middleware
        await middleware.dispatch(request, middleware.call_next)

        # Check headers were added
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers

    @pytest.mark.asyncio
    async def test_middleware_returns_429_when_limited(self):
        """Test middleware returns 429 when rate limited."""
        limiter = RateLimiter(requests_per_minute=1)
        middleware = RateLimitMiddleware(MagicMock(), limiter=limiter)

        # Mock request
        request = MagicMock()
        request.headers = {}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"

        # Use up the limit
        limiter.is_allowed("127.0.0.1")

        # Mock next handler
        middleware.call_next = AsyncMock()

        # Call middleware - should return 429 without calling next
        from starlette.responses import JSONResponse
        result = await middleware.dispatch(request, middleware.call_next)

        assert isinstance(result, JSONResponse)
        assert result.status_code == 429
        middleware.call_next.assert_not_called()
