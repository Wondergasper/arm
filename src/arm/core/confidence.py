"""Confidence calibration for verification results."""
from typing import Optional

from arm.config.settings import settings
from arm.models.schemas import Claim, ClaimVerification, Evidence, VerificationStatus


class ConfidenceCalibrator:
    """Calibrate confidence scores for verification results."""

    def __init__(self) -> None:
        """Initialize confidence calibrator."""
        self.high_threshold = settings.msrv.confidence_thresholds["high"]
        self.medium_threshold = settings.msrv.confidence_thresholds["medium"]

    def calibrate_confidence(
        self,
        claim: Claim,
        evidence: list[Evidence],
        semantic_similarity: float,
        verification_status: VerificationStatus,
    ) -> float:
        """Calibrate confidence score for a claim verification.

        Combines multiple signals:
        - Claim extraction confidence
        - Semantic similarity score
        - Evidence reliability
        - Number of supporting evidence sources

        Args:
            claim: Original claim
            evidence: Retrieved evidence
            semantic_similarity: Similarity score
            verification_status: Verification status

        Returns:
            Calibrated confidence score (0.0-1.0)
        """
        if not evidence or verification_status == VerificationStatus.ERROR:
            return 0.0

        # Base confidence from claim extraction
        base_confidence = claim.confidence

        # Evidence reliability factor (average of all evidence)
        evidence_reliability = (
            sum(e.reliability_score for e in evidence) / len(evidence)
            if evidence
            else 0.0
        )

        # Semantic similarity contribution
        similarity_weight = semantic_similarity

        # Evidence count bonus (more sources = higher confidence, up to 3)
        evidence_count_bonus = min(len(evidence) / 3.0, 1.0) * 0.1

        # Weighted combination
        confidence = (
            base_confidence * 0.2
            + evidence_reliability * 0.3
            + similarity_weight * 0.4
            + evidence_count_bonus * 0.1
        )

        # Apply status-based adjustments
        if verification_status == VerificationStatus.VERIFIED:
            confidence = min(confidence + 0.1, 1.0)
        elif verification_status == VerificationStatus.FLAGGED:
            confidence = max(confidence - 0.2, 0.0)
        elif verification_status == VerificationStatus.UNVERIFIED:
            confidence = max(confidence * 0.5, 0.0)

        return round(confidence, 3)

    def get_confidence_level(self, confidence: float) -> str:
        """Get confidence level label.

        Args:
            confidence: Confidence score

        Returns:
            Confidence level: 'high', 'medium', or 'low'
        """
        if confidence >= self.high_threshold:
            return "high"
        elif confidence >= self.medium_threshold:
            return "medium"
        else:
            return "low"

    def aggregate_confidence(self, verifications: list[ClaimVerification]) -> float:
        """Aggregate confidence across multiple claim verifications.

        Args:
            verifications: List of claim verifications

        Returns:
            Overall confidence score
        """
        if not verifications:
            return 0.0

        # Weighted average by claim confidence
        total_weight = 0.0
        weighted_sum = 0.0

        for verification in verifications:
            weight = verification.claim.confidence
            weighted_sum += verification.confidence_score * weight
            total_weight += weight

        if total_weight == 0:
            return 0.0

        return round(weighted_sum / total_weight, 3)

    def should_trigger_review(self, confidence: float, status: VerificationStatus) -> bool:
        """Determine if human review should be triggered.

        Args:
            confidence: Confidence score
            status: Verification status

        Returns:
            True if human review is recommended
        """
        # Trigger review for low confidence or flagged content
        if confidence < self.medium_threshold:
            return True

        if status in [VerificationStatus.FLAGGED, VerificationStatus.ERROR]:
            return True

        return False
