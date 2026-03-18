"""Semantic consistency checker for claim-evidence verification."""
import numpy as np
from sentence_transformers import SentenceTransformer, util

from arm.config.settings import settings
from arm.models.schemas import Claim, Evidence, VerificationStatus


class SemanticChecker:
    """Check semantic consistency between claims and evidence."""

    def __init__(self) -> None:
        """Initialize semantic checker."""
        # Use a lightweight, fast embedding model
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        
        # Load thresholds from config
        self.verified_threshold = settings.msrv.semantic_similarity["verified"]
        self.uncertain_threshold = settings.msrv.semantic_similarity["uncertain"]

    async def check_consistency(
        self, claim: Claim, evidence_list: list[Evidence]
    ) -> tuple[float, VerificationStatus]:
        """Check semantic consistency between claim and evidence.

        Args:
            claim: Claim to verify
            evidence_list: List of evidence to compare against

        Returns:
            Tuple of (similarity_score, verification_status)
        """
        if not evidence_list:
            return 0.0, VerificationStatus.UNVERIFIED

        # Generate embedding for claim
        claim_embedding = self.model.encode(claim.text, convert_to_tensor=True)

        # Generate embeddings for all evidence
        evidence_texts = [e.content for e in evidence_list]
        evidence_embeddings = self.model.encode(evidence_texts, convert_to_tensor=True)

        # Calculate cosine similarities
        similarities = util.cos_sim(claim_embedding, evidence_embeddings)[0]

        # Weight by evidence reliability scores
        weighted_scores = []
        for sim, evidence in zip(similarities, evidence_list):
            weighted_score = float(sim) * evidence.reliability_score
            weighted_scores.append(weighted_score)

        # Use maximum weighted similarity as final score
        max_similarity = max(weighted_scores) if weighted_scores else 0.0

        # Determine verification status based on threshold
        if max_similarity >= self.verified_threshold:
            status = VerificationStatus.VERIFIED
        elif max_similarity >= self.uncertain_threshold:
            status = VerificationStatus.UNCERTAIN
        else:
            status = VerificationStatus.FLAGGED

        return max_similarity, status

    async def batch_check_consistency(
        self, claims: list[Claim], evidence_map: dict[str, list[Evidence]]
    ) -> dict[str, tuple[float, VerificationStatus]]:
        """Check consistency for multiple claims in batch.

        Args:
            claims: List of claims
            evidence_map: Dictionary mapping claim IDs to evidence lists

        Returns:
            Dictionary mapping claim IDs to (similarity, status) tuples
        """
        results = {}
        
        for claim in claims:
            evidence = evidence_map.get(claim.id, [])
            similarity, status = await self.check_consistency(claim, evidence)
            results[claim.id] = (similarity, status)

        return results

    def get_embedding(self, text: str) -> np.ndarray:
        """Get embedding vector for text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        return self.model.encode(text, convert_to_numpy=True)
