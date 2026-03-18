"""Tests for claim extraction."""
import pytest

from arm.core.claim_extractor import ClaimExtractor
from arm.models.schemas import ClaimType


@pytest.fixture
def extractor():
    """Create claim extractor instance."""
    return ClaimExtractor()


@pytest.mark.asyncio
async def test_extract_simple_claim(extractor):
    """Test extracting a simple factual claim."""
    text = "Python was created by Guido van Rossum in 1991."
    
    claims = await extractor.extract_claims(text)
    
    assert len(claims) > 0
    assert claims[0].claim_type == ClaimType.FACTUAL
    assert claims[0].confidence > 0.0


@pytest.mark.asyncio
async def test_extract_multiple_claims(extractor):
    """Test extracting multiple claims."""
    text = """
    The Eiffel Tower is in Paris, France. It was completed in 1889.
    The tower stands at 330 meters tall.
    """
    
    claims = await extractor.extract_claims(text)
    
    assert len(claims) >= 2
    assert all(c.confidence > 0.0 for c in claims)


@pytest.mark.asyncio
async def test_empty_text(extractor):
    """Test with empty text."""
    claims = await extractor.extract_claims("")
    
    assert len(claims) == 0


@pytest.mark.asyncio
async def test_non_factual_content(extractor):
    """Test with non-factual content."""
    text = "Hello! How are you today?"
    
    claims = await extractor.extract_claims(text)
    
    # Should return empty or non-verifiable claims
    assert len(claims) == 0 or all(
        c.claim_type == ClaimType.NON_VERIFIABLE for c in claims
    )


@pytest.mark.asyncio
async def test_claim_id_uniqueness(extractor):
    """Test that claim IDs are unique."""
    text = "Water boils at 100°C. Ice melts at 0°C."
    
    claims = await extractor.extract_claims(text)
    
    claim_ids = [c.id for c in claims]
    assert len(claim_ids) == len(set(claim_ids))
