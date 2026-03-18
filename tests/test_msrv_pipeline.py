"""Integration tests for MSRV pipeline."""
import pytest

from arm.core.msrv_pipeline import MSRVPipeline
from arm.models.schemas import ValidationMode, VerificationStatus, VerifyRequest


@pytest.fixture
def pipeline():
    """Create MSRV pipeline instance."""
    return MSRVPipeline()


@pytest.mark.asyncio
async def test_verify_factual_response(pipeline):
    """Test verifying a factual response."""
    request = VerifyRequest(
        query="Who discovered penicillin?",
        response="Penicillin was discovered by Alexander Fleming in 1928.",
        validation_mode=ValidationMode.STANDARD,
    )
    
    result = await pipeline.verify_response(request)
    
    assert result.overall_confidence > 0.0
    assert len(result.claim_verifications) > 0
    assert result.processing_time_ms > 0


@pytest.mark.asyncio
async def test_verify_with_quick_mode(pipeline):
    """Test quick validation mode."""
    request = VerifyRequest(
        query="What is the capital of France?",
        response="The capital of France is Paris.",
        validation_mode=ValidationMode.QUICK,
    )
    
    result = await pipeline.verify_response(request)
    
    assert result.validation_mode == ValidationMode.QUICK
    # Quick mode should be faster
    assert result.processing_time_ms < 5000


@pytest.mark.asyncio
async def test_verify_empty_response(pipeline):
    """Test with empty response."""
    request = VerifyRequest(
        query="Test query",
        response="",
        validation_mode=ValidationMode.STANDARD,
    )
    
    result = await pipeline.verify_response(request)
    
    assert result.overall_status == VerificationStatus.UNVERIFIED
    assert len(result.warnings) > 0


@pytest.mark.asyncio
async def test_verify_non_factual_response(pipeline):
    """Test with non-factual response."""
    request = VerifyRequest(
        query="How are you?",
        response="I'm doing well, thank you!",
        validation_mode=ValidationMode.STANDARD,
    )
    
    result = await pipeline.verify_response(request)
    
    # Should handle gracefully
    assert result.overall_status in [
        VerificationStatus.UNVERIFIED,
        VerificationStatus.VERIFIED,
    ]


@pytest.mark.asyncio
async def test_verify_with_multiple_claims(pipeline):
    """Test response with multiple claims."""
    request = VerifyRequest(
        query="Tell me about Python",
        response="""Python is a high-level programming language. 
        It was created by Guido van Rossum in 1991. 
        Python is widely used for web development and data science.""",
        validation_mode=ValidationMode.STANDARD,
    )
    
    result = await pipeline.verify_response(request)
    
    assert len(result.claim_verifications) >= 2
    assert result.metadata["total_claims"] >= 2


@pytest.mark.asyncio
async def test_deep_validation_mode(pipeline):
    """Test deep validation mode."""
    request = VerifyRequest(
        query="What is DNA?",
        response="DNA is deoxyribonucleic acid, the hereditary material in humans.",
        validation_mode=ValidationMode.DEEP,
    )
    
    result = await pipeline.verify_response(request)
    
    assert result.validation_mode == ValidationMode.DEEP
    # Deep mode should include critiques
    assert result.processing_time_ms > 0
