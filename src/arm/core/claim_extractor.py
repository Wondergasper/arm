"""Claim extraction engine for MSRV pipeline."""
import hashlib
import json
import re
from typing import Any

from arm.config.settings import settings
from arm.llm import BaseLLMProvider, get_llm_provider
from arm.models.schemas import Claim, ClaimType


class ClaimExtractor:
    """Extract verifiable claims from AI responses."""

    def __init__(self, provider: BaseLLMProvider | None = None) -> None:
        """Initialize claim extractor.

        Args:
            provider: LLM provider instance (uses default if None)
        """
        self.llm = provider or get_llm_provider()
        self.system_prompt = self._get_system_prompt()

    def _get_system_prompt(self) -> str:
        """Get system prompt for claim extraction."""
        return """You are a claim extraction system. Extract factual claims that can be verified.

For each claim, identify:
1. The claim text (verbatim from source)
2. Claim type: factual, opinion, prediction, instruction, or non_verifiable
3. Named entities mentioned
4. Your confidence in the extraction (0.0-1.0)
5. Character span in the original text (start, end)

Return JSON format:
{
  "claims": [
    {
      "text": "Nigeria gained independence in 1960",
      "claim_type": "factual",
      "entities": ["Nigeria", "1960"],
      "confidence": 0.95,
      "source_span": [0, 35]
    }
  ]
}

Only extract claims that can be fact-checked. Skip greetings, questions, and purely subjective statements."""

    def _generate_claim_id(self, text: str) -> str:
        """Generate unique ID for claim."""
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    async def extract_claims(self, text: str) -> list[Claim]:
        """Extract claims from text.

        Args:
            text: Text to extract claims from

        Returns:
            List of extracted claims
        """
        if not text or len(text.strip()) < 10:
            return []

        try:
            prompt = f"Extract verifiable claims from this text:\n\n{text}"

            # Use LLM to extract structured claims
            data = await self.llm.invoke_json(
                prompt=prompt,
                system_prompt=self.system_prompt,
            )

            claims = []
            for claim_data in data.get("claims", []):
                claim = Claim(
                    id=self._generate_claim_id(claim_data["text"]),
                    text=claim_data["text"],
                    claim_type=ClaimType(claim_data.get("claim_type", "factual")),
                    entities=claim_data.get("entities", []),
                    confidence=claim_data.get("confidence", 0.5),
                    source_span=tuple(claim_data.get("source_span", [0, len(text)])),
                )
                claims.append(claim)

            return claims

        except Exception as e:
            # Fallback: simple sentence splitting
            return self._fallback_extraction(text)

    def _fallback_extraction(self, text: str) -> list[Claim]:
        """Fallback claim extraction using simple heuristics."""
        sentences = [s.strip() for s in text.split(".") if len(s.strip()) > 20]
        claims = []

        for i, sentence in enumerate(sentences):
            # Simple entity extraction (capitalized words)
            entities = re.findall(r'\b[A-Z][a-z]+\b', sentence)
            
            claim = Claim(
                id=self._generate_claim_id(sentence),
                text=sentence,
                claim_type=ClaimType.FACTUAL,
                entities=list(set(entities)),
                confidence=0.6,  # Lower confidence for fallback
                source_span=(0, len(sentence)),
            )
            claims.append(claim)

        return claims[:5]  # Limit to top 5 claims
