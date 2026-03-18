"""Self-critique engine for MSRV pipeline."""
from typing import Optional

from arm.config.settings import settings
from arm.llm import BaseLLMProvider, get_llm_provider
from arm.models.schemas import ClaimVerification


class SelfCritiqueEngine:
    """Self-critique engine for validation review."""

    def __init__(self, provider: BaseLLMProvider | None = None) -> None:
        """Initialize self-critique engine.

        Args:
            provider: LLM provider instance (uses default if None)
        """
        self.llm = provider or get_llm_provider()
        self.system_prompt = self._get_system_prompt()

    def _get_system_prompt(self) -> str:
        """Get system prompt for self-critique."""
        return """You are a fact-checking critic. Review AI-generated responses for:
1. Factual errors or inaccuracies
2. Logical inconsistencies
3. Unsupported claims
4. Potential biases or misleading statements
5. Missing important context

Be thorough but concise. Focus on accuracy and reliability."""

    def _build_critique_prompt(
        self,
        query: str,
        response: str,
        claim_text: str,
        status: str,
        evidence_summary: str,
        confidence: str,
    ) -> str:
        """Build critique prompt."""
        return f"""Review this AI response and its verification:

Original Query: {query}
AI Response: {response}

Claim: {claim_text}
Verification Status: {status}
Evidence: {evidence_summary}
Confidence: {confidence}

Identify any issues, errors, or concerns. If the response is accurate, state "No issues found."

Your critique:"""

    async def critique_verification(
        self, query: str, response: str, verification: ClaimVerification
    ) -> Optional[str]:
        """Generate critique for a claim verification.

        Args:
            query: Original user query
            response: AI response
            verification: Claim verification result

        Returns:
            Critique notes
        """
        # Prepare evidence summary
        evidence_summary = "\n".join(
            [f"- {e.source}: {e.content[:100]}..." for e in verification.evidence[:3]]
        )

        if not evidence_summary:
            evidence_summary = "No evidence retrieved"

        # Generate critique
        try:
            prompt = self._build_critique_prompt(
                query=query,
                response=response,
                claim_text=verification.claim.text,
                status=verification.status.value,
                evidence_summary=evidence_summary,
                confidence=f"{verification.confidence_score:.2f}",
            )

            critique = await self.llm.invoke(prompt, self.system_prompt)
            critique = critique.strip()

            # Filter out "no issues" responses
            if "no issues" in critique.lower() or len(critique) < 20:
                return None

            return critique

        except Exception as e:
            return f"Critique failed: {str(e)}"

    async def batch_critique(
        self, query: str, response: str, verifications: list[ClaimVerification]
    ) -> dict[str, Optional[str]]:
        """Generate critiques for multiple verifications.

        Args:
            query: Original query
            response: AI response
            verifications: List of claim verifications

        Returns:
            Dictionary mapping claim IDs to critique notes
        """
        critiques = {}

        for verification in verifications:
            # Only critique uncertain or flagged claims
            if verification.confidence_score < 0.75:
                critique = await self.critique_verification(query, response, verification)
                critiques[verification.claim.id] = critique
            else:
                critiques[verification.claim.id] = None

        return critiques
