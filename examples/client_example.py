"""Example client usage for ARM API."""
import asyncio

import httpx


class ARMClient:
    """Simple ARM API client."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize client."""
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)

    async def verify(
        self,
        query: str,
        response: str,
        validation_mode: str = "standard",
        stream: bool = False,
    ) -> dict:
        """Verify an AI response.

        Args:
            query: Original user query
            response: AI-generated response
            validation_mode: Validation depth (quick, standard, deep)
            stream: Enable streaming

        Returns:
            Verification result
        """
        result = await self.client.post(
            f"{self.base_url}/verify",
            json={
                "query": query,
                "response": response,
                "validation_mode": validation_mode,
                "stream": stream,
            },
        )
        result.raise_for_status()
        return result.json()

    async def health(self) -> dict:
        """Check system health."""
        result = await self.client.get(f"{self.base_url}/health")
        result.raise_for_status()
        return result.json()

    async def metrics(self) -> dict:
        """Get system metrics."""
        result = await self.client.get(f"{self.base_url}/metrics")
        result.raise_for_status()
        return result.json()

    async def close(self) -> None:
        """Close client connection."""
        await self.client.aclose()


async def main():
    """Example usage."""
    client = ARMClient()

    try:
        # Check health
        print("Checking system health...")
        health = await client.health()
        print(f"Status: {health['status']}\n")

        # Example 1: Verify a factual claim
        print("Example 1: Factual claim verification")
        result = await client.verify(
            query="Who invented the telephone?",
            response="The telephone was invented by Alexander Graham Bell in 1876.",
            validation_mode="standard",
        )
        print(f"Confidence: {result['overall_confidence']:.2f}")
        print(f"Status: {result['overall_status']}")
        print(f"Claims verified: {result['metadata']['verified_claims']}")
        print(f"Processing time: {result['processing_time_ms']:.0f}ms\n")

        # Example 2: Quick mode for real-time applications
        print("Example 2: Quick validation mode")
        result = await client.verify(
            query="What is Python?",
            response="Python is a high-level programming language.",
            validation_mode="quick",
        )
        print(f"Confidence: {result['overall_confidence']:.2f}")
        print(f"Processing time: {result['processing_time_ms']:.0f}ms\n")

        # Example 3: Deep validation for critical domains
        print("Example 3: Deep validation mode")
        result = await client.verify(
            query="What causes heart disease?",
            response="Heart disease is primarily caused by high blood pressure, high cholesterol, and smoking.",
            validation_mode="deep",
        )
        print(f"Confidence: {result['overall_confidence']:.2f}")
        print(f"Status: {result['overall_status']}")
        print(f"Warnings: {len(result['warnings'])}")
        print(f"Processing time: {result['processing_time_ms']:.0f}ms\n")

        # Example 4: Handling potentially false claims
        print("Example 4: Detecting potential hallucination")
        result = await client.verify(
            query="When was the Eiffel Tower built?",
            response="The Eiffel Tower was built in 2005.",  # Incorrect
            validation_mode="standard",
        )
        print(f"Confidence: {result['overall_confidence']:.2f}")
        print(f"Status: {result['overall_status']}")
        if result["warnings"]:
            print(f"Warnings detected: {result['warnings']}")
        print()

        # Get metrics
        print("System metrics:")
        metrics = await client.metrics()
        print(f"Total verifications: {metrics['total_verifications']}")
        print(f"Average latency: {metrics['average_latency_ms']:.0f}ms")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
