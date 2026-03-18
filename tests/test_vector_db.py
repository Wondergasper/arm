"""Tests for vector database."""
import pytest

from arm.models.schemas import Claim, Evidence
from arm.vector_db import VectorDatabase, get_vector_db


@pytest.fixture
def vector_db():
    """Create vector database instance."""
    return VectorDatabase(index_path=None)  # Don't save to disk for tests


@pytest.fixture
def sample_evidence():
    """Create sample evidence."""
    return Evidence(
        source="wikipedia",
        content="Paris is the capital of France.",
        url="https://wikipedia.org/wiki/Paris",
        reliability_score=0.95,
    )


@pytest.fixture
def sample_claim():
    """Create sample claim."""
    return Claim(
        id="test_claim_1",
        text="Paris is the capital of France",
        claim_type="factual",
        entities=["Paris", "France"],
        confidence=0.95,
        source_span=(0, 30),
    )


def test_vector_db_initialization(vector_db):
    """Test vector database initialization."""
    assert vector_db.dimension == 384
    assert vector_db.index.ntotal == 0
    assert len(vector_db.metadata) == 0


def test_add_evidence(vector_db, sample_evidence):
    """Test adding evidence to vector database."""
    index = vector_db.add_evidence(sample_evidence)

    assert index == 0
    assert vector_db.index.ntotal == 1
    assert len(vector_db.metadata) == 1
    assert vector_db.metadata[0]["source"] == "wikipedia"


def test_add_evidence_batch(vector_db, sample_evidence):
    """Test adding batch of evidence."""
    evidence_list = [
        sample_evidence,
        Evidence(
            source="knowledge_graph",
            content="France is a country in Europe.",
            reliability_score=0.9,
        ),
    ]

    indices = vector_db.add_evidence_batch(evidence_list)

    assert len(indices) == 2
    assert vector_db.index.ntotal == 2
    assert indices == [0, 1]


def test_search(vector_db, sample_evidence):
    """Test searching vector database."""
    # Add evidence
    vector_db.add_evidence(sample_evidence)

    # Search with similar query
    results = vector_db.search("What is the capital of France?", top_k=5)

    assert len(results) == 1
    evidence, similarity = results[0]
    assert evidence.source == "wikipedia"
    assert similarity > 0.5  # Should be similar


def test_search_by_claim(vector_db, sample_evidence, sample_claim):
    """Test searching by claim."""
    # Add evidence
    vector_db.add_evidence(sample_evidence)

    # Search by claim
    results = vector_db.search_by_claim(sample_claim, top_k=5)

    assert len(results) == 1
    evidence, similarity = results[0]

    # Should find the matching evidence with high similarity
    assert similarity > 0.7
    assert evidence.source == "wikipedia"


def test_search_empty_database(vector_db):
    """Test searching empty database."""
    results = vector_db.search("test query", top_k=5)
    assert len(results) == 0


def test_get_stats(vector_db, sample_evidence):
    """Test database statistics."""
    # Add some evidence
    vector_db.add_evidence(sample_evidence)

    stats = vector_db.get_stats()

    assert stats["total_vectors"] == 1
    assert stats["active_vectors"] == 1
    assert stats["dimension"] == 384


def test_clear(vector_db, sample_evidence):
    """Test clearing database."""
    # Add evidence
    vector_db.add_evidence(sample_evidence)
    assert vector_db.index.ntotal == 1

    # Clear
    vector_db.clear()

    assert vector_db.index.ntotal == 0
    assert len(vector_db.metadata) == 0


def test_singleton():
    """Test singleton pattern."""
    db1 = get_vector_db()
    db2 = get_vector_db()

    assert db1 is db2


def test_multiple_evidence_search(vector_db):
    """Test search with multiple evidence."""
    # Add multiple evidence
    evidence_list = [
        Evidence(
            source="wikipedia",
            content="Alexander Fleming discovered penicillin in 1928.",
            reliability_score=0.95,
        ),
        Evidence(
            source="knowledge_graph",
            content="Penicillin is an antibiotic.",
            reliability_score=0.9,
        ),
        Evidence(
            source="wikipedia",
            content="Paris is the capital of France.",
            reliability_score=0.95,
        ),
    ]

    vector_db.add_evidence_batch(evidence_list)

    # Search for penicillin
    results = vector_db.search("Who discovered penicillin?", top_k=5)

    # Should find penicillin-related evidence first
    assert len(results) >= 1
    assert "penicillin" in results[0][0].content.lower() or "fleming" in results[0][0].content.lower()
