"""Multi-Stage Response Validation (MSRV) Pipeline."""
import time
from typing import Optional

from arm.config.settings import settings
from arm.core.claim_extractor import ClaimExtractor
from arm.core.confidence import ConfidenceCalibrator
from arm.core.evidence_retriever import EvidenceRetriever
from arm.core.self_critique import SelfCritiqueEngine
from arm.core.semantic_checker import SemanticChecker
from arm.models.schemas import (
    ClaimVerification,
    ValidationMode,
    VerificationStatus,
    VerifyRequest,
    VerifyResponse,
)


class MSRVPipeline:
    """Multi-Stage Response Validation pipeline orchestrator."""

    def __init__(self) -> None:
        """Initialize MSRV pipeline components."""
        self.claim_extractor = ClaimExtractor()
        self.evidence_retriever = EvidenceRetriever()
        self.semantic_checker = SemanticChecker()
        self.confidence_calibrator = ConfidenceCalibrator()
        self.self_critique = SelfCritiqueEngine()

    async def verify_response(self, request: VerifyRequest) -> VerifyResponse:
        """Run full MSRV pipeline on AI response.

        Args:
            request: Verification request

        Returns:
            Verification response with detailed results
        """
        start_time = time.time()
        warnings = []

        try:
            # Stage 1: Claim Extraction
            claims = await self.claim_extractor.extract_claims(request.response)

            if not claims:
                return self._create_empty_response(
                    request, time.time() - start_time, ["No verifiable claims found"]
                )

            # Stage 2: Evidence Retrieval
            evidence_map = await self.evidence_retriever.retrieve_evidence_batch(claims)

            # Stage 3: Semantic Consistency Check
            consistency_results = await self.semantic_checker.batch_check_consistency(
                claims, evidence_map
            )

            # Stage 4: Confidence Calibration
            verifications = []
            for claim in claims:
                evidence = evidence_map.get(claim.id, [])
                similarity, status = consistency_results.get(
                    claim.id, (0.0, VerificationStatus.UNVERIFIED)
                )

                confidence = self.confidence_calibrator.calibrate_confidence(
                    claim, evidence, similarity, status
                )

                verification = ClaimVerification(
                    claim=claim,
                    status=status,
                    evidence=evidence,
                    semantic_similarity=similarity,
                    confidence_score=confidence,
                    critique_notes=None,
                )
                verifications.append(verification)

            # Stage 5: Self-Critique (for standard/deep modes)
            if request.validation_mode in [ValidationMode.STANDARD, ValidationMode.DEEP]:
                critiques = await self.self_critique.batch_critique(
                    request.query, request.response, verifications
                )
                
                # Add critiques to verifications
                for verification in verifications:
                    critique = critiques.get(verification.claim.id)
                    if critique:
                        verification.critique_notes = critique

            # Aggregate results
            overall_confidence = self.confidence_calibrator.aggregate_confidence(verifications)
            overall_status = self._determine_overall_status(verifications)

            # Generate warnings
            for verification in verifications:
                if verification.status == VerificationStatus.FLAGGED:
                    warnings.append(f"Flagged claim: {verification.claim.text[:50]}...")
                elif verification.status == VerificationStatus.UNCERTAIN:
                    warnings.append(f"Uncertain claim: {verification.claim.text[:50]}...")

            processing_time = (time.time() - start_time) * 1000

            return VerifyResponse(
                original_response=request.response,
                verified_response=self._build_verified_response(
                    request.response, verifications
                ),
                overall_status=overall_status,
                overall_confidence=overall_confidence,
                claim_verifications=verifications,
                validation_mode=request.validation_mode,
                processing_time_ms=round(processing_time, 2),
                warnings=warnings,
                metadata={
                    "total_claims": len(claims),
                    "verified_claims": sum(
                        1 for v in verifications if v.status == VerificationStatus.VERIFIED
                    ),
                    "flagged_claims": sum(
                        1 for v in verifications if v.status == VerificationStatus.FLAGGED
                    ),
                },
            )

        except Exception as e:
            # Error handling with degraded mode
            return self._create_error_response(request, str(e), time.time() - start_time)

    def _determine_overall_status(
        self, verifications: list[ClaimVerification]
    ) -> VerificationStatus:
        """Determine overall verification status.

        Args:
            verifications: List of claim verifications

        Returns:
            Overall status
        """
        if not verifications:
            return VerificationStatus.UNVERIFIED

        # If any claim is flagged, overall is flagged
        if any(v.status == VerificationStatus.FLAGGED for v in verifications):
            return VerificationStatus.FLAGGED

        # If all claims verified, overall is verified
        if all(v.status == VerificationStatus.VERIFIED for v in verifications):
            return VerificationStatus.VERIFIED

        # If mix of verified and uncertain
        verified_count = sum(1 for v in verifications if v.status == VerificationStatus.VERIFIED)
        if verified_count >= len(verifications) / 2:
            return VerificationStatus.UNCERTAIN

        return VerificationStatus.UNVERIFIED

    def _build_verified_response(
        self, original_response: str, verifications: list[ClaimVerification]
    ) -> str:
        """Build verified response with annotations.

        Args:
            original_response: Original AI response
            verifications: Claim verifications

        Returns:
            Annotated response
        """
        # For now, return original with verification summary
        verified = [v for v in verifications if v.status == VerificationStatus.VERIFIED]
        flagged = [v for v in verifications if v.status == VerificationStatus.FLAGGED]

        annotations = []
        if flagged:
            annotations.append(
                f"\n\n⚠️ Warning: {len(flagged)} claim(s) could not be verified."
            )

        return original_response + "".join(annotations)

    def _create_empty_response(
        self, request: VerifyRequest, elapsed: float, warnings: list[str]
    ) -> VerifyResponse:
        """Create response when no claims found."""
        return VerifyResponse(
            original_response=request.response,
            verified_response=request.response,
            overall_status=VerificationStatus.UNVERIFIED,
            overall_confidence=0.0,
            claim_verifications=[],
            validation_mode=request.validation_mode,
            processing_time_ms=round(elapsed * 1000, 2),
            warnings=warnings,
            metadata={},
        )

    def _create_error_response(
        self, request: VerifyRequest, error: str, elapsed: float
    ) -> VerifyResponse:
        """Create error response."""
        return VerifyResponse(
            original_response=request.response,
            verified_response=request.response,
            overall_status=VerificationStatus.ERROR,
            overall_confidence=0.0,
            claim_verifications=[],
            validation_mode=request.validation_mode,
            processing_time_ms=round(elapsed * 1000, 2),
            warnings=[f"Verification failed: {error}"],
            metadata={"error": error},
        )
