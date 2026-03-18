"""Resilience patterns for ARM."""
import asyncio
import time
from enum import Enum
from functools import wraps
from typing import Any, Callable, Optional, TypeVar

from arm.config.settings import settings

T = TypeVar("T")


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject calls
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is open."""

    pass


class CircuitBreaker:
    """Circuit breaker pattern implementation."""

    def __init__(
        self,
        failure_threshold: int = None,
        timeout_seconds: int = None,
        half_open_max_calls: int = None,
    ) -> None:
        """Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            timeout_seconds: Time to wait before trying again
            half_open_max_calls: Max calls to allow in half-open state
        """
        cb_settings = settings.resilience.circuit_breaker
        self.failure_threshold = failure_threshold or cb_settings.failure_threshold
        self.timeout_seconds = timeout_seconds or cb_settings.timeout_seconds
        self.half_open_max_calls = half_open_max_calls or cb_settings.half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        if self._state == CircuitState.OPEN:
            # Check if timeout has passed
            if self._last_failure_time:
                elapsed = time.time() - self._last_failure_time
                if elapsed >= self.timeout_seconds:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
        return self._state

    @property
    def is_closed(self) -> bool:
        """Check if circuit is closed (normal operation)."""
        return self.state == CircuitState.CLOSED

    @property
    def is_open(self) -> bool:
        """Check if circuit is open (failing)."""
        return self.state == CircuitState.OPEN

    @property
    def is_half_open(self) -> bool:
        """Check if circuit is half-open (testing)."""
        return self.state == CircuitState.HALF_OPEN

    async def call(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        """Execute function with circuit breaker protection.

        Args:
            func: Function to execute
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerError: If circuit is open
        """
        async with self._lock:
            current_state = self.state

            if current_state == CircuitState.OPEN:
                raise CircuitBreakerError(
                    f"Circuit breaker is OPEN. Retry after {self.timeout_seconds}s"
                )

            if current_state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    raise CircuitBreakerError("Circuit breaker half-open limit reached")
                self._half_open_calls += 1

        try:
            result = await func(*args, **kwargs)
            await self._on_success()
            return result
        except Exception as e:
            await self._on_failure()
            raise

    async def _on_success(self) -> None:
        """Handle successful call."""
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.half_open_max_calls:
                    # Reset to closed
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    self._success_count = 0
                    self._half_open_calls = 0
            elif self._state == CircuitState.CLOSED:
                # Reset failure count on success
                self._failure_count = 0

    async def _on_failure(self) -> None:
        """Handle failed call."""
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                # Immediately open on failure in half-open
                self._state = CircuitState.OPEN
                self._success_count = 0
            elif self._failure_count >= self.failure_threshold:
                # Open circuit after threshold
                self._state = CircuitState.OPEN

    def get_stats(self) -> dict:
        """Get circuit breaker statistics."""
        return {
            "state": self.state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "last_failure_time": self._last_failure_time,
        }

    def reset(self) -> None:
        """Reset circuit breaker to initial state."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time = None
        self._half_open_calls = 0


def with_circuit_breaker(cb: CircuitBreaker) -> Callable:
    """Decorator to add circuit breaker to async function.

    Args:
        cb: Circuit breaker instance

    Returns:
        Decorated function
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            return await cb.call(func, *args, **kwargs)

        return wrapper

    return decorator


class RetryHandler:
    """Retry with exponential backoff."""

    def __init__(
        self,
        max_attempts: int = None,
        initial_delay: float = None,
        max_delay: float = None,
        exponential_base: float = None,
    ) -> None:
        """Initialize retry handler.

        Args:
            max_attempts: Maximum retry attempts
            initial_delay: Initial delay in seconds
            max_delay: Maximum delay in seconds
            exponential_base: Base for exponential backoff
        """
        retry_settings = settings.resilience.retry
        self.max_attempts = max_attempts or retry_settings.max_attempts
        self.initial_delay = initial_delay or retry_settings.initial_delay_seconds
        self.max_delay = max_delay or retry_settings.max_delay_seconds
        self.exponential_base = exponential_base or retry_settings.exponential_base

    async def execute(
        self,
        func: Callable,
        *args: Any,
        on_retry: Optional[Callable] = None,
        **kwargs: Any,
    ) -> Any:
        """Execute function with retry logic.

        Args:
            func: Function to execute
            *args: Positional arguments
            on_retry: Callback on each retry attempt
            **kwargs: Keyword arguments

        Returns:
            Function result

        Raises:
            Last exception if all retries fail
        """
        last_exception = None

        for attempt in range(self.max_attempts):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e

                if attempt < self.max_attempts - 1:
                    if on_retry:
                        await on_retry(attempt, e)

                    # Calculate delay with exponential backoff
                    delay = min(
                        self.initial_delay * (self.exponential_base**attempt),
                        self.max_delay,
                    )
                    await asyncio.sleep(delay)

        raise last_exception


class DegradedModeHandler:
    """Handle degraded mode operation."""

    def __init__(self) -> None:
        """Initialize degraded mode handler."""
        self._degraded = False
        self._degraded_reason: Optional[str] = None
        self._enabled = settings.resilience.degraded_mode.enabled

    @property
    def is_degraded(self) -> bool:
        """Check if system is in degraded mode."""
        return self._degraded and self._enabled

    def enter_degraded(self, reason: str) -> None:
        """Enter degraded mode."""
        self._degraded = True
        self._degraded_reason = reason

    def exit_degraded(self) -> None:
        """Exit degraded mode."""
        self._degraded = False
        self._degraded_reason = None

    def get_fallback_value(self, operation: str) -> Any:
        """Get fallback value for operation.

        Args:
            operation: Operation name

        Returns:
            Fallback value
        """
        fallbacks = {
            "evidence_retrieval": [],
            "claim_extraction": [],
            "semantic_check": (0.0, "unverified"),
            "confidence_calibration": 0.0,
            "self_critique": None,
        }
        return fallbacks.get(operation, None)

    def get_status(self) -> dict:
        """Get degraded mode status."""
        return {
            "is_degraded": self.is_degraded,
            "reason": self._degraded_reason,
            "enabled": self._enabled,
        }


# Global instances
_circuit_breaker: Optional[CircuitBreaker] = None
_retry_handler: Optional[RetryHandler] = None
_degraded_mode: Optional[DegradedModeHandler] = None


def get_circuit_breaker() -> CircuitBreaker:
    """Get or create circuit breaker instance."""
    global _circuit_breaker
    if _circuit_breaker is None:
        _circuit_breaker = CircuitBreaker()
    return _circuit_breaker


def get_retry_handler() -> RetryHandler:
    """Get or create retry handler instance."""
    global _retry_handler
    if _retry_handler is None:
        _retry_handler = RetryHandler()
    return _retry_handler


def get_degraded_mode() -> DegradedModeHandler:
    """Get or create degraded mode handler instance."""
    global _degraded_mode
    if _degraded_mode is None:
        _degraded_mode = DegradedModeHandler()
    return _degraded_mode
