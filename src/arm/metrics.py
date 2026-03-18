"""Prometheus metrics collection for ARM."""
import time
from typing import Optional

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Summary,
    generate_latest,
)

# Request metrics
VERIFICATION_REQUESTS = Counter(
    "arm_verification_requests_total",
    "Total number of verification requests",
    ["status", "validation_mode"],
)

VERIFICATION_DURATION = Histogram(
    "arm_verification_duration_seconds",
    "Time spent on verification",
    ["validation_mode"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0),
)

VERIFICATION_IN_PROGRESS = Gauge(
    "arm_verification_in_progress",
    "Number of verifications currently in progress",
)

# Confidence metrics
CONFIDENCE_SCORE = Histogram(
    "arm_confidence_score",
    "Distribution of confidence scores",
    buckets=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0),
)

CONFIDENCE_LEVEL = Gauge(
    "arm_confidence_level",
    "Current average confidence level",
    ["level"],  # high, medium, low
)

# Claim metrics
CLAIM_STATUS = Counter(
    "arm_claim_status_total",
    "Claim verification status counts",
    ["status"],  # verified, uncertain, flagged, unverified
)

CLAIM_COUNT = Summary(
    "arm_claims_per_verification",
    "Number of claims extracted per verification",
)

# Hallucination metrics
HALLUCINATION_COUNT = Counter(
    "arm_hallucinations_detected_total",
    "Total hallucinations detected",
    ["severity"],  # low, medium, high
)

HALLUCINATION_RATE = Gauge(
    "arm_hallucination_rate",
    "Current hallucination rate (last 100 requests)",
)

# Cache metrics
CACHE_REQUESTS = Counter(
    "arm_cache_requests_total",
    "Total cache requests",
    ["type"],  # response, evidence, embedding
)

CACHE_HITS = Counter(
    "arm_cache_hits_total",
    "Total cache hits",
    ["type"],
)

CACHE_HIT_RATE = Gauge(
    "arm_cache_hit_rate",
    "Current cache hit rate",
)

CACHE_SIZE = Gauge(
    "arm_cache_size",
    "Current cache size (number of keys)",
)

# Component health
COMPONENT_HEALTH = Gauge(
    "arm_component_health",
    "Component health status (1=healthy, 0=unhealthy)",
    ["component"],  # pipeline, llm, cache, database, vector_db
)

# Circuit breaker metrics
CIRCUIT_BREAKER_STATE = Gauge(
    "arm_circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=open, 2=half_open)",
    ["operation"],
)

CIRCUIT_BREAKER_FAILURES = Counter(
    "arm_circuit_breaker_failures_total",
    "Total circuit breaker trips",
    ["operation"],
)

# Error metrics
ERROR_COUNT = Counter(
    "arm_errors_total",
    "Total errors by type",
    ["error_type", "component"],
)

# LLM metrics
LLM_REQUESTS = Counter(
    "arm_llm_requests_total",
    "Total LLM API requests",
    ["provider", "model", "status"],
)

LLM_TOKENS = Counter(
    "arm_llm_tokens_total",
    "Total tokens used",
    ["provider", "type"],  # type: prompt, completion
)

LLM_LATENCY = Histogram(
    "arm_llm_latency_seconds",
    "LLM API latency",
    ["provider"],
    buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 30.0),
)


class MetricsCollector:
    """Collect and manage ARM metrics."""

    def __init__(self) -> None:
        """Initialize metrics collector."""
        self._request_counts: list[dict] = []
        self._hallucination_counts: list[bool] = []

    def start_verification(self, validation_mode: str) -> None:
        """Record start of verification."""
        VERIFICATION_IN_PROGRESS.inc()

    def end_verification(
        self,
        validation_mode: str,
        status: str,
        duration: float,
        confidence: float,
        claim_count: int,
        flagged_count: int,
    ) -> None:
        """Record end of verification."""
        VERIFICATION_IN_PROGRESS.dec()
        VERIFICATION_REQUESTS.labels(status=status, validation_mode=validation_mode).inc()
        VERIFICATION_DURATION.labels(validation_mode=validation_mode).observe(duration)
        CONFIDENCE_SCORE.observe(confidence)
        CLAIM_COUNT.observe(claim_count)

        # Record confidence level
        if confidence >= 0.85:
            CONFIDENCE_LEVEL.labels(level="high").set(confidence)
        elif confidence >= 0.60:
            CONFIDENCE_LEVEL.labels(level="medium").set(confidence)
        else:
            CONFIDENCE_LEVEL.labels(level="low").set(confidence)

        # Record claim statuses
        CLAIM_STATUS.labels(status="verified").inc(claim_count - flagged_count)
        if flagged_count > 0:
            CLAIM_STATUS.labels(status="flagged").inc(flagged_count)
            HALLUCINATION_COUNT.labels(severity="high" if flagged_count > 2 else "medium").inc()

        # Track for rate calculation
        self._request_counts.append({"status": status, "confidence": confidence})
        self._hallucination_counts.append(flagged_count > 0)

        # Keep only last 100
        if len(self._request_counts) > 100:
            self._request_counts = self._request_counts[-100:]
            self._hallucination_counts = self._hallucination_counts[-100:]

        # Update hallucination rate
        self._update_hallucination_rate()

    def _update_hallucination_rate(self) -> None:
        """Update hallucination rate gauge."""
        if self._hallucination_counts:
            rate = sum(self._hallucination_counts) / len(self._hallucination_counts)
            HALLUCINATION_RATE.set(rate)

    def record_cache_hit(self, cache_type: str) -> None:
        """Record cache hit."""
        CACHE_REQUESTS.labels(type=cache_type).inc()
        CACHE_HITS.labels(type=cache_type).inc()
        self._update_cache_hit_rate()

    def record_cache_miss(self, cache_type: str) -> None:
        """Record cache miss."""
        CACHE_REQUESTS.labels(type=cache_type).inc()

    def _update_cache_hit_rate(self) -> None:
        """Update cache hit rate."""
        total = int(CACHE_REQUESTS.labels(type="response")._value.get() or 0)
        hits = int(CACHE_HITS.labels(type="response")._value.get() or 0)
        if total > 0:
            CACHE_HIT_RATE.set(hits / total)

    def record_llm_request(
        self, provider: str, model: str, status: str, tokens_prompt: int = 0, tokens_completion: int = 0
    ) -> None:
        """Record LLM API request."""
        LLM_REQUESTS.labels(provider=provider, model=model, status=status).inc()
        if tokens_prompt > 0:
            LLM_TOKENS.labels(provider=provider, type="prompt").inc(tokens_prompt)
        if tokens_completion > 0:
            LLM_TOKENS.labels(provider=provider, type="completion").inc(tokens_completion)

    def record_llm_latency(self, provider: str, latency: float) -> None:
        """Record LLM API latency."""
        LLM_LATENCY.labels(provider=provider).observe(latency)

    def record_error(self, error_type: str, component: str) -> None:
        """Record error."""
        ERROR_COUNT.labels(error_type=error_type, component=component).inc()

    def set_component_health(self, component: str, healthy: bool) -> None:
        """Set component health status."""
        COMPONENT_HEALTH.labels(component=component).set(1 if healthy else 0)

    def set_circuit_breaker_state(self, operation: str, state: int) -> None:
        """Set circuit breaker state."""
        CIRCUIT_BREAKER_STATE.labels(operation=operation).set(state)

    def record_circuit_breaker_trip(self, operation: str) -> None:
        """Record circuit breaker trip."""
        CIRCUIT_BREAKER_FAILURES.labels(operation=operation).inc()

    def get_summary(self) -> dict:
        """Get metrics summary."""
        return {
            "total_verifications": int(VERIFICATION_REQUESTS._value.get() or 0),
            "hallucination_rate": float(HALLUCINATION_RATE._value.get() or 0),
            "cache_hit_rate": float(CACHE_HIT_RATE._value.get() or 0),
            "average_confidence": self._calculate_average_confidence(),
            "component_health": self._get_component_health_summary(),
        }

    def _calculate_average_confidence(self) -> float:
        """Calculate average confidence from recent requests."""
        if not self._request_counts:
            return 0.0
        return sum(r["confidence"] for r in self._request_counts) / len(self._request_counts)

    def _get_component_health_summary(self) -> dict:
        """Get component health summary."""
        components = ["pipeline", "llm", "cache", "database", "vector_db"]
        health = {}
        for component in components:
            value = COMPONENT_HEALTH.labels(component=component)._value.get()
            health[component] = bool(value) if value is not None else False
        return health


# Global metrics collector
_metrics: Optional[MetricsCollector] = None


def get_metrics() -> MetricsCollector:
    """Get or create metrics collector instance."""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics


def get_prometheus_metrics() -> bytes:
    """Get Prometheus format metrics."""
    return generate_latest()


def get_content_type() -> str:
    """Get Prometheus content type."""
    return CONTENT_TYPE_LATEST
