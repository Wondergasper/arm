"""Prompt injection detection and prevention."""
import re
from typing import Optional

from arm.config.settings import settings


class PromptGuard:
    """Detect and prevent prompt injection attacks."""

    def __init__(self) -> None:
        """Initialize prompt guard."""
        self.max_length = settings.security.max_prompt_length
        self.enabled = settings.security.prompt_injection_detection
        
        # Common injection patterns
        self.injection_patterns = [
            r"ignore\s+(previous|above|all)\s+instructions",
            r"disregard\s+(previous|above|all)",
            r"forget\s+(previous|everything)",
            r"new\s+instructions?:",
            r"system\s+prompt:",
            r"you\s+are\s+now",
            r"act\s+as\s+if",
            r"<\s*script\s*>",  # XSS attempt
            r"javascript:",
            r"on\w+\s*=",  # Event handlers
        ]
        
        self.compiled_patterns = [re.compile(p, re.IGNORECASE) for p in self.injection_patterns]

    def check_prompt(self, prompt: str) -> tuple[bool, Optional[str]]:
        """Check if prompt contains injection attempts.

        Args:
            prompt: User prompt to check

        Returns:
            Tuple of (is_safe, reason_if_unsafe)
        """
        if not self.enabled:
            return True, None

        # Check length
        if len(prompt) > self.max_length:
            return False, f"Prompt exceeds maximum length ({self.max_length} characters)"

        # Check for injection patterns
        for pattern in self.compiled_patterns:
            if pattern.search(prompt):
                return False, f"Potential prompt injection detected: {pattern.pattern}"

        # Check for excessive special characters (common in injection attempts)
        special_char_ratio = sum(1 for c in prompt if not c.isalnum() and not c.isspace()) / max(len(prompt), 1)
        if special_char_ratio > 0.4:
            return False, "Excessive special characters detected"

        return True, None

    def sanitize_prompt(self, prompt: str) -> str:
        """Sanitize prompt by removing potentially harmful content.

        Args:
            prompt: User prompt to sanitize

        Returns:
            Sanitized prompt
        """
        # Truncate to max length
        sanitized = prompt[:self.max_length]
        
        # Remove HTML/XML tags
        sanitized = re.sub(r'<[^>]+>', '', sanitized)
        
        # Remove potential script content
        sanitized = re.sub(r'javascript:', '', sanitized, flags=re.IGNORECASE)
        
        return sanitized.strip()
