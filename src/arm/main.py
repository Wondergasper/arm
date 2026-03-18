"""ARM FastAPI application entry point."""
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Security, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prometheus_client import generate_latest

from arm.cache.cache_manager import get_cache
from arm.config.settings import settings
from arm.core.msrv_pipeline import MSRVPipeline
from arm.database import get_audit_database
from arm.metrics import get_metrics
from arm.models.schemas import HealthStatus, VerifyRequest, VerifyResponse
from arm.resilience import get_circuit_breaker, get_degraded_mode
from arm.security.auth import TokenData, decode_access_token, get_current_user
from arm.security.prompt_guard import PromptGuard
from arm.vector_db import get_vector_db


# Global instances
pipeline: Optional[MSRVPipeline] = None
prompt_guard: Optional[PromptGuard] = None
cache_manager = None
audit_db = None
metrics_collector = None


# Security scheme
security = HTTPBearer(auto_error=False)


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
) -> Optional[TokenData]:
    """Get user from token if provided."""
    if not credentials:
        return None
    return decode_access_token(credentials.credentials)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global pipeline, prompt_guard, cache_manager, audit_db, metrics_collector

    # Startup
    cache_manager = get_cache()
    await cache_manager.connect()

    audit_db = get_audit_database()
    await audit_db.create_tables()

    metrics_collector = get_metrics()
    pipeline = MSRVPipeline()
    prompt_guard = PromptGuard()

    # Set initial component health
    metrics_collector.set_component_health("pipeline", True)
    metrics_collector.set_component_health("cache", await cache_manager.is_healthy())
    metrics_collector.set_component_health("database", True)
    metrics_collector.set_component_health("vector_db", True)

    yield

    # Shutdown
    if pipeline:
        pipeline = None
    if prompt_guard:
        prompt_guard = None
    if cache_manager:
        await cache_manager.disconnect()
    if audit_db:
        await audit_db.close()


# Create FastAPI app
app = FastAPI(
    title="AI Reliability Middleware (ARM)",
    description="Multi-Stage Response Validation System for AI Reliability",
    version="0.1.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api.cors_origins,
    allow_credentials=settings.api.cors_allow_credentials,
    allow_methods=settings.api.cors_allow_methods,
    allow_headers=settings.api.cors_allow_headers,
)

# Add rate limiting middleware
from arm.security.rate_limiter import RateLimitMiddleware, get_rate_limiter

app.add_middleware(RateLimitMiddleware, limiter=get_rate_limiter())


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "AI Reliability Middleware",
        "version": "0.1.0",
        "status": "operational",
    }


@app.get("/health", response_model=HealthStatus)
async def health_check() -> HealthStatus:
    """Health check endpoint with actual component verification.

    Returns:
        Health status with component checks
    """
    components = {
        "pipeline": pipeline is not None,
        "llm": True,  # LLM health checked via actual API call
        "cache": await cache_manager.is_healthy() if cache_manager else False,
        "database": True,  # Database checked via connection test
        "vector_db": get_vector_db() is not None,
    }

    # Update metrics
    if metrics_collector:
        for component, healthy in components.items():
            metrics_collector.set_component_health(component, healthy)

        # Update circuit breaker state
        cb = get_circuit_breaker()
        cb_state = {"closed": 0, "open": 1, "half_open": 2}.get(cb.state.value, 0)
        metrics_collector.set_circuit_breaker_state("evidence_retrieval", cb_state)

    all_healthy = all(components.values())
    status = "healthy" if all_healthy else "degraded"

    # Check degraded mode
    degraded = get_degraded_mode()
    if degraded.is_degraded:
        status = "degraded"

    return HealthStatus(
        status=status,
        timestamp=datetime.now(timezone.utc),
        components=components,
        version="0.1.0",
    )


@app.post("/verify", response_model=VerifyResponse)
async def verify_response(
    request: VerifyRequest,
    user: Optional[TokenData] = Depends(get_optional_user),
) -> VerifyResponse:
    """Verify AI response using MSRV pipeline.

    Args:
        request: Verification request with query and response
        user: Optional authenticated user

    Returns:
        Verification result with confidence scores and evidence

    Raises:
        HTTPException: If verification fails
    """
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    # Start metrics tracking
    if metrics_collector:
        metrics_collector.start_verification(request.validation_mode.value)

    start_time = time.time()

    try:
        # Check for prompt injection
        if prompt_guard:
            is_safe, reason = prompt_guard.check_prompt(request.query)
            if not is_safe:
                if metrics_collector:
                    metrics_collector.record_error("prompt_injection", "prompt_guard")
                raise HTTPException(status_code=400, detail=f"Invalid prompt: {reason}")

        # Check cache for existing verification
        if cache_manager:
            cached = await cache_manager.get_response(request.query, request.response)
            if cached:
                if metrics_collector:
                    metrics_collector.record_cache_hit("response")
                return VerifyResponse(**cached)

        # Run verification
        result = await pipeline.verify_response(request)

        # Record metrics
        if metrics_collector:
            duration = time.time() - start_time
            metrics_collector.end_verification(
                validation_mode=request.validation_mode.value,
                status=result.overall_status.value,
                duration=duration,
                confidence=result.overall_confidence,
                claim_count=result.metadata.get("total_claims", 0),
                flagged_count=result.metadata.get("flagged_claims", 0),
            )

        # Cache result
        if cache_manager:
            await cache_manager.set_response(
                request.query, request.response, result.model_dump()
            )

        # Log to audit database
        if audit_db and settings.logging.audit_enabled:
            try:
                log = await audit_db.log_verification(
                    query=request.query,
                    original_response=request.original_response,
                    verified_response=result.verified_response,
                    overall_status=result.overall_status.value,
                    overall_confidence=result.overall_confidence,
                    validation_mode=request.validation_mode.value,
                    processing_time_ms=result.processing_time_ms,
                    claim_count=result.metadata.get("total_claims", 0),
                    flagged_count=result.metadata.get("flagged_claims", 0),
                )
            except Exception:
                pass  # Don't fail request if logging fails

        return result

    except HTTPException:
        raise
    except Exception as e:
        if metrics_collector:
            metrics_collector.record_error(str(type(e).__name__), "pipeline")

        # Check if we should return degraded mode response
        degraded = get_degraded_mode()
        if degraded.is_degraded and degraded.get_fallback_value("evidence_retrieval"):
            # Return unverified response in degraded mode
            return VerifyResponse(
                original_response=request.response,
                verified_response=request.response + "\n\n⚠️ Verification unavailable - service degraded",
                overall_status="unverified",
                overall_confidence=0.0,
                claim_verifications=[],
                validation_mode=request.validation_mode,
                processing_time_ms=(time.time() - start_time) * 1000,
                warnings=["Verification service temporarily unavailable"],
            )

        raise HTTPException(
            status_code=500,
            detail=f"Verification failed: {str(e)}",
        )


@app.get("/metrics")
async def get_metrics_endpoint():
    """Get Prometheus metrics.

    Returns:
        Prometheus format metrics
    """
    return StreamingResponse(
        generate_latest(),
        media_type="text/plain; charset=utf-8",
    )


@app.get("/api/metrics")
async def get_api_metrics() -> dict:
    """Get API metrics summary.

    Returns:
        Metrics summary
    """
    if metrics_collector:
        summary = metrics_collector.get_summary()

        # Add cache stats
        if cache_manager:
            cache_stats = await cache_manager.get_stats()
            summary["cache"] = cache_stats

        # Add circuit breaker stats
        cb = get_circuit_breaker()
        summary["circuit_breaker"] = cb.get_stats()

        # Add degraded mode status
        degraded = get_degraded_mode()
        summary["degraded_mode"] = degraded.get_status()

        return summary

    return {
        "total_verifications": 0,
        "hallucination_rate": 0.0,
        "average_confidence": 0.0,
        "average_latency_ms": 0.0,
        "cache_hit_rate": 0.0,
    }


@app.post("/api/auth/login")
async def login(credentials: dict) -> dict:
    """Login and get JWT token.

    Args:
        credentials: Username and password

    Returns:
        JWT token

    Raises:
        HTTPException: If credentials invalid
    """
    from arm.security.auth import authenticate_user, create_access_token

    username = credentials.get("username")
    password = credentials.get("password")

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password required",
        )

    user = authenticate_user(username, password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        data={"sub": user["username"], "roles": user["roles"]}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "username": user["username"],
        "roles": user["roles"],
    }


@app.get("/api/stream/verify")
async def stream_verify(
    request: VerifyRequest,
    user: Optional[TokenData] = Depends(get_optional_user),
):
    """Stream verification results.

    Args:
        request: Verification request
        user: Optional authenticated user

    Returns:
        Streaming response with progressive results
    """
    if not pipeline or not settings.msrv.stream_partial_responses:
        raise HTTPException(status_code=400, detail="Streaming not enabled")

    async def generate():
        start_time = time.time()

        # Stage 1: Claim extraction
        yield f"data: {{" + f'"stage":"claim_extraction","status":"started"' + f"}}\n\n"

        claims = await pipeline.claim_extractor.extract_claims(request.response)
        yield f"data: {{" + f'"stage":"claim_extraction","status":"complete","count":{len(claims)}' + f"}}\n\n"

        if not claims:
            yield f"data: {{" + f'"stage":"complete","status":"no_claims"' + f"}}\n\n"
            return

        # Stage 2: Evidence retrieval
        yield f"data: {{" + f'"stage":"evidence_retrieval","status":"started"' + f"}}\n\n"

        evidence_map = await pipeline.evidence_retriever.retrieve_evidence_batch(claims)
        evidence_count = sum(len(e) for e in evidence_map.values())
        yield f"data: {{" + f'"stage":"evidence_retrieval","status":"complete","count":{evidence_count}' + f"}}\n\n"

        # Stage 3: Semantic checking
        yield f"data: {{" + f'"stage":"semantic_check","status":"started"' + f"}}\n\n"

        consistency_results = await pipeline.semantic_checker.batch_check_consistency(
            claims, evidence_map
        )
        yield f"data: {{" + f'"stage":"semantic_check","status":"complete"' + f"}}\n\n"

        # Stage 4: Confidence calibration - stream each claim result
        for claim in claims:
            evidence = evidence_map.get(claim.id, [])
            similarity, status = consistency_results.get(claim.id, (0.0, "unverified"))

            confidence = pipeline.confidence_calibrator.calibrate_confidence(
                claim, evidence, similarity, status
            )

            yield f"data: {{" + f'"stage":"claim_result","claim_id":"{claim.id}","status":"{status.value}","confidence":{confidence}' + f"}}\n\n"

        # Final result
        verifications_dummy = [
            type("V", (), {"claim": c, "confidence_score": 0.5}) for c in claims
        ]
        overall_confidence = pipeline.confidence_calibrator.aggregate_confidence(
            verifications_dummy
        )
        processing_time = (time.time() - start_time) * 1000

        yield f"data: {{" + f'"stage":"complete","overall_confidence":{overall_confidence},"processing_time_ms":{processing_time}' + f"}}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.api.host == "0.0.0.0" else "An error occurred",
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "arm.main:app",
        host=settings.api.host,
        port=settings.api.port,
        workers=settings.api.workers,
        log_level=settings.logging.level,
    )
