"""Tests for resilience patterns."""
import pytest

from arm.resilience import (
    CircuitBreaker,
    CircuitBreakerError,
    CircuitState,
    DegradedModeHandler,
    RetryHandler,
)


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    @pytest.fixture
    def circuit_breaker(self):
        """Create circuit breaker instance."""
        return CircuitBreaker(
            failure_threshold=3,
            timeout_seconds=1,
            half_open_max_calls=2,
        )

    @pytest.mark.asyncio
    async def test_initial_state(self, circuit_breaker):
        """Test circuit breaker starts closed."""
        assert circuit_breaker.state == CircuitState.CLOSED
        assert circuit_breaker.is_closed

    @pytest.mark.asyncio
    async def test_opens_after_failures(self, circuit_breaker):
        """Test circuit opens after threshold failures."""
        async def failing_func():
            raise Exception("Test failure")

        # Fail 3 times
        for _ in range(3):
            try:
                await circuit_breaker.call(failing_func)
            except Exception:
                pass

        assert circuit_breaker.state == CircuitState.OPEN
        assert circuit_breaker.is_open

    @pytest.mark.asyncio
    async def test_rejects_when_open(self, circuit_breaker):
        """Test circuit rejects calls when open."""
        async def failing_func():
            raise Exception("Test failure")

        # Open the circuit
        for _ in range(3):
            try:
                await circuit_breaker.call(failing_func)
            except Exception:
                pass

        # Should raise CircuitBreakerError
        with pytest.raises(CircuitBreakerError):
            await circuit_breaker.call(failing_func)

    @pytest.mark.asyncio
    async def test_half_open_after_timeout(self, circuit_breaker):
        """Test circuit goes half-open after timeout."""
        async def failing_func():
            raise Exception("Test failure")

        # Open the circuit
        for _ in range(3):
            try:
                await circuit_breaker.call(failing_func)
            except Exception:
                pass

        assert circuit_breaker.state == CircuitState.OPEN

        # Wait for timeout
        import asyncio
        await asyncio.sleep(1.5)

        # Should be half-open now
        assert circuit_breaker.state == CircuitState.HALF_OPEN

    @pytest.mark.asyncio
    async def test_closes_on_success_in_half_open(self, circuit_breaker):
        """Test circuit closes on success in half-open state."""
        async def failing_func():
            raise Exception("Test failure")

        async def success_func():
            return "success"

        # Open the circuit
        for _ in range(3):
            try:
                await circuit_breaker.call(failing_func)
            except Exception:
                pass

        # Wait for timeout
        import asyncio
        await asyncio.sleep(1.5)

        # Successful calls should close circuit
        result = await circuit_breaker.call(success_func)
        assert result == "success"

        # Circuit should still be half-open (need multiple successes)
        result = await circuit_breaker.call(success_func)
        assert result == "success"

        # Now should be closed
        assert circuit_breaker.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_stats(self, circuit_breaker):
        """Test circuit breaker statistics."""
        stats = circuit_breaker.get_stats()

        assert "state" in stats
        assert "failure_count" in stats
        assert "success_count" in stats

    @pytest.mark.asyncio
    async def test_reset(self, circuit_breaker):
        """Test circuit breaker reset."""
        async def failing_func():
            raise Exception("Test failure")

        # Open the circuit
        for _ in range(3):
            try:
                await circuit_breaker.call(failing_func)
            except Exception:
                pass

        assert circuit_breaker.state == CircuitState.OPEN

        # Reset
        circuit_breaker.reset()

        assert circuit_breaker.state == CircuitState.CLOSED
        assert circuit_breaker._failure_count == 0


class TestRetryHandler:
    """Test retry handler with exponential backoff."""

    @pytest.fixture
    def retry_handler(self):
        """Create retry handler instance."""
        return RetryHandler(
            max_attempts=3,
            initial_delay=0.1,
            max_delay=1.0,
            exponential_base=2,
        )

    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self, retry_handler):
        """Test success on first attempt."""
        async def success_func():
            return "success"

        result = await retry_handler.execute(success_func)
        assert result == "success"

    @pytest.mark.asyncio
    async def test_success_after_retries(self, retry_handler):
        """Test success after retries."""
        attempt_count = 0

        async def fail_then_succeed():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise Exception("Temporary failure")
            return "success"

        result = await retry_handler.execute(fail_then_succeed)
        assert result == "success"
        assert attempt_count == 3

    @pytest.mark.asyncio
    async def test_failure_after_max_attempts(self, retry_handler):
        """Test failure after max attempts."""
        async def always_fail():
            raise Exception("Always fails")

        with pytest.raises(Exception, match="Always fails"):
            await retry_handler.execute(always_fail)

    @pytest.mark.asyncio
    async def test_on_retry_callback(self, retry_handler):
        """Test on_retry callback is called."""
        retry_count = 0

        async def on_retry(attempt, error):
            nonlocal retry_count
            retry_count += 1

        async def fail_twice():
            nonlocal retry_count
            if retry_count < 2:
                raise Exception("Fail")
            return "success"

        await retry_handler.execute(fail_twice, on_retry=on_retry)
        assert retry_count == 2


class TestDegradedModeHandler:
    """Test degraded mode handler."""

    @pytest.fixture
    def degraded_mode(self):
        """Create degraded mode handler instance."""
        return DegradedModeHandler()

    def test_initial_state(self, degraded_mode):
        """Test initial state is not degraded."""
        assert degraded_mode.is_degraded is False
        assert degraded_mode._degraded is False

    def test_enter_degraded(self, degraded_mode):
        """Test entering degraded mode."""
        degraded_mode.enter_degraded("Test reason")

        assert degraded_mode.is_degraded is True
        assert degraded_mode._degraded_reason == "Test reason"

    def test_exit_degraded(self, degraded_mode):
        """Test exiting degraded mode."""
        degraded_mode.enter_degraded("Test reason")
        degraded_mode.exit_degraded()

        assert degraded_mode.is_degraded is False
        assert degraded_mode._degraded_reason is None

    def test_fallback_values(self, degraded_mode):
        """Test fallback values for operations."""
        degraded_mode.enter_degraded("Test")

        assert degraded_mode.get_fallback_value("evidence_retrieval") == []
        assert degraded_mode.get_fallback_value("claim_extraction") == []
        assert degraded_mode.get_fallback_value("semantic_check") == (0.0, "unverified")
        assert degraded_mode.get_fallback_value("unknown_op") is None

    def test_status(self, degraded_mode):
        """Test status output."""
        status = degraded_mode.get_status()

        assert "is_degraded" in status
        assert "reason" in status
        assert "enabled" in status
