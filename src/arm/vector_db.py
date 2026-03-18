"""Vector database integration for evidence storage."""
import json
import os
from pathlib import Path
from typing import Optional

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from arm.models.schemas import Claim, Evidence


class VectorDatabase:
    """FAISS-based vector database for evidence storage."""

    def __init__(self, index_path: Optional[str] = None, dimension: int = 384) -> None:
        """Initialize vector database.

        Args:
            index_path: Path to save/load index
            dimension: Embedding dimension (384 for all-MiniLM-L6-v2)
        """
        self.dimension = dimension
        self.index_path = index_path or "data/vector_index.faiss"
        self.metadata_path = index_path + ".json" if index_path else "data/vector_metadata.json"

        # Initialize embedding model
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

        # Initialize FAISS index
        self.index = faiss.IndexFlatIP(self.dimension)  # Inner product for cosine similarity
        self.metadata: list[dict] = []

        # Load existing index if available
        self._load_index()

    def _load_index(self) -> None:
        """Load index from disk if exists."""
        if self.index_path and os.path.exists(self.index_path):
            try:
                self.index = faiss.read_index(self.index_path)
                if os.path.exists(self.metadata_path):
                    with open(self.metadata_path, "r") as f:
                        self.metadata = json.load(f)
            except Exception:
                pass  # Start fresh if load fails

    def save_index(self) -> None:
        """Save index to disk."""
        try:
            # Create directory if needed
            index_dir = os.path.dirname(self.index_path)
            if index_dir:
                os.makedirs(index_dir, exist_ok=True)

            faiss.write_index(self.index, self.index_path)
            with open(self.metadata_path, "w") as f:
                json.dump(self.metadata, f, indent=2)
        except Exception:
            pass

    def _normalize(self, vector: np.ndarray) -> np.ndarray:
        """Normalize vector for cosine similarity."""
        norm = np.linalg.norm(vector)
        if norm > 0:
            return vector / norm
        return vector

    def add_evidence(self, evidence: Evidence, text: Optional[str] = None) -> int:
        """Add evidence to vector database.

        Args:
            evidence: Evidence object
            text: Text to embed (defaults to evidence.content)

        Returns:
            Index of added vector
        """
        text = text or evidence.content

        # Generate embedding
        embedding = self.model.encode(text, convert_to_numpy=True)
        embedding = self._normalize(embedding.reshape(1, -1))

        # Add to index
        index = self.index.ntotal
        self.index.add(embedding.astype("float32"))

        # Store metadata
        self.metadata.append({
            "index": index,
            "source": evidence.source,
            "content": evidence.content,
            "url": evidence.url,
            "reliability_score": evidence.reliability_score,
        })

        return index

    def add_evidence_batch(self, evidences: list[Evidence], texts: Optional[list[str]] = None) -> list[int]:
        """Add multiple evidences to vector database.

        Args:
            evidences: List of evidence objects
            texts: List of texts to embed

        Returns:
            List of indices
        """
        if not evidences:
            return []

        texts = texts or [e.content for e in evidences]

        # Generate embeddings in batch
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        embeddings = np.array([self._normalize(e) for e in embeddings])

        # Add to index
        start_index = self.index.ntotal
        self.index.add(embeddings.astype("float32"))

        # Store metadata
        for i, evidence in enumerate(evidences):
            self.metadata.append({
                "index": start_index + i,
                "source": evidence.source,
                "content": evidence.content,
                "url": evidence.url,
                "reliability_score": evidence.reliability_score,
            })

        return list(range(start_index, start_index + len(evidences)))

    def search(self, query: str, top_k: int = 5) -> list[tuple[Evidence, float]]:
        """Search for similar evidence.

        Args:
            query: Query text
            top_k: Number of results to return

        Returns:
            List of (Evidence, similarity_score) tuples
        """
        if self.index.ntotal == 0:
            return []

        # Generate query embedding
        query_embedding = self.model.encode(query, convert_to_numpy=True)
        query_embedding = self._normalize(query_embedding.reshape(1, -1))

        # Search
        k = min(top_k, self.index.ntotal)
        similarities, indices = self.index.search(query_embedding.astype("float32"), k)

        results = []
        for sim, idx in zip(similarities[0], indices[0]):
            if idx < len(self.metadata):
                meta = self.metadata[idx]
                evidence = Evidence(
                    source=meta["source"],
                    content=meta["content"],
                    url=meta.get("url"),
                    reliability_score=meta.get("reliability_score", 0.5),
                )
                results.append((evidence, float(sim)))

        return results

    def search_by_claim(self, claim: Claim, top_k: int = 5) -> list[tuple[Evidence, float]]:
        """Search for evidence similar to a claim.

        Args:
            claim: Claim to search for
            top_k: Number of results

        Returns:
            List of (Evidence, similarity_score) tuples
        """
        return self.search(claim.text, top_k)

    def delete_by_index(self, index: int) -> bool:
        """Delete evidence by index.

        Args:
            index: Index to delete

        Returns:
            True if deleted
        """
        if index >= len(self.metadata):
            return False

        # FAISS doesn't support direct deletion, mark as deleted
        self.metadata[index]["deleted"] = True
        return True

    def get_stats(self) -> dict:
        """Get database statistics."""
        active_count = sum(1 for m in self.metadata if not m.get("deleted", False))
        return {
            "total_vectors": self.index.ntotal,
            "active_vectors": active_count,
            "dimension": self.dimension,
            "index_type": type(self.index).__name__,
        }

    def clear(self) -> None:
        """Clear all data."""
        self.index = faiss.IndexFlatIP(self.dimension)
        self.metadata = []


# Global vector DB instance
_vector_db: Optional[VectorDatabase] = None


def get_vector_db() -> VectorDatabase:
    """Get or create vector database instance."""
    global _vector_db
    if _vector_db is None:
        _vector_db = VectorDatabase()
    return _vector_db
