"""Evidence retrieval system for claim verification."""
import asyncio
from datetime import datetime, timezone
from typing import Optional

import httpx
import wikipedia

from arm.cache.cache_manager import get_cache
from arm.config.settings import settings
from arm.models.schemas import Claim, Evidence
from arm.resilience import (
    CircuitBreaker,
    DegradedModeHandler,
    RetryHandler,
    get_circuit_breaker,
    get_degraded_mode,
    get_retry_handler,
)
from arm.vector_db import get_vector_db


class EvidenceRetriever:
    """Retrieve evidence from multiple trusted sources."""

    def __init__(self) -> None:
        """Initialize evidence retriever."""
        self.timeout = settings.evidence.timeout_seconds
        self.max_sources = settings.evidence.max_sources_per_claim
        self.sources = settings.evidence.sources
        self.cache = get_cache()
        self.circuit_breaker = get_circuit_breaker()
        self.retry_handler = get_retry_handler()
        self.degraded_mode = get_degraded_mode()
        self.vector_db = get_vector_db()

    async def retrieve_evidence(self, claim: Claim) -> list[Evidence]:
        """Retrieve evidence for a claim from multiple sources.

        Args:
            claim: Claim to verify

        Returns:
            List of evidence from various sources
        """
        # Check cache first
        cached = await self.cache.get_evidence(claim.text)
        if cached:
            return [Evidence(**e) for e in cached]

        evidence_list: list[Evidence] = []

        # Try each source in cascade
        for source_name in self.sources:
            try:
                if source_name == "wikipedia_api":
                    evidence = await self._search_wikipedia(claim)
                elif source_name == "vector_db":
                    evidence = await self._search_vector_db(claim)
                elif source_name == "knowledge_graph":
                    evidence = await self._search_knowledge_graph(claim)
                else:
                    continue

                if evidence:
                    evidence_list.extend(evidence)

                # Stop if we have enough evidence
                if len(evidence_list) >= self.max_sources:
                    break

            except Exception as e:
                # Log error and continue to next source
                if settings.evidence.fallback_enabled:
                    continue
                else:
                    raise

        # Cache results
        if evidence_list:
            await self.cache.set_evidence(
                claim.text, [e.model_dump() for e in evidence_list]
            )

        return evidence_list[: self.max_sources]

    async def _search_wikipedia(self, claim: Claim) -> list[Evidence]:
        """Search Wikipedia for evidence.

        Args:
            claim: Claim to search for

        Returns:
            List of evidence from Wikipedia
        """
        evidence_list: list[Evidence] = []

        try:
            # Extract search query from claim entities or use full text
            search_query = " ".join(claim.entities) if claim.entities else claim.text

            # Search Wikipedia
            search_results = await asyncio.to_thread(
                wikipedia.search, search_query, results=3
            )

            for result in search_results[:2]:  # Top 2 results
                try:
                    page = await asyncio.to_thread(wikipedia.page, result, auto_suggest=False)
                    
                    # Get summary as evidence
                    evidence = Evidence(
                        source="wikipedia_api",
                        content=page.summary[:500],  # First 500 chars
                        url=page.url,
                        reliability_score=0.9,  # Wikipedia is highly reliable
                        retrieved_at=datetime.now(timezone.utc),
                    )
                    evidence_list.append(evidence)

                except wikipedia.exceptions.DisambiguationError as e:
                    # Use first disambiguation option
                    if e.options:
                        page = await asyncio.to_thread(
                            wikipedia.page, e.options[0], auto_suggest=False
                        )
                        evidence = Evidence(
                            source="wikipedia_api",
                            content=page.summary[:500],
                            url=page.url,
                            reliability_score=0.85,
                            retrieved_at=datetime.now(timezone.utc),
                        )
                        evidence_list.append(evidence)
                except Exception:
                    continue

        except Exception as e:
            pass

        return evidence_list

    async def _search_vector_db(self, claim: Claim) -> list[Evidence]:
        """Search vector database for evidence.

        Args:
            claim: Claim to search for

        Returns:
            List of evidence from vector DB
        """
        try:
            results = self.vector_db.search_by_claim(claim, top_k=self.max_sources)
            evidence_list = []
            for evidence, similarity in results:
                if similarity > 0.5:  # Minimum similarity threshold
                    evidence_list.append(evidence)
            return evidence_list
        except Exception:
            if self.degraded_mode.is_degraded:
                return self.degraded_mode.get_fallback_value("evidence_retrieval")
            raise

    async def _search_knowledge_graph(self, claim: Claim) -> list[Evidence]:
        """Search knowledge graph for evidence.

        Args:
            claim: Claim to search for

        Returns:
            List of evidence from knowledge graph
        """
        # Placeholder for knowledge graph implementation
        # In production, this would query a graph database like Neo4j
        # For now, return empty list (other sources will be used)
        return []

    async def retrieve_evidence_batch(self, claims: list[Claim]) -> dict[str, list[Evidence]]:
        """Retrieve evidence for multiple claims in parallel.

        Args:
            claims: List of claims to verify

        Returns:
            Dictionary mapping claim IDs to evidence lists
        """
        tasks = [self.retrieve_evidence(claim) for claim in claims]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        evidence_map = {}
        for claim, result in zip(claims, results):
            if isinstance(result, Exception):
                evidence_map[claim.id] = []
            else:
                evidence_map[claim.id] = result

        return evidence_map
