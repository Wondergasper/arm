"""Configuration management for ARM."""
import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class MSRVSettings(BaseSettings):
    """MSRV pipeline configuration."""

    confidence_thresholds: dict[str, float] = Field(
        default={"high": 0.85, "medium": 0.60}
    )
    semantic_similarity: dict[str, float] = Field(
        default={"verified": 0.85, "uncertain": 0.60}
    )
    validation_mode: str = "standard"
    cross_model_enabled: bool = False
    stream_partial_responses: bool = True


class EvidenceSettings(BaseSettings):
    """Evidence retrieval configuration."""

    sources: list[str] = Field(default=["wikipedia_api", "vector_db"])
    fallback_enabled: bool = True
    cache_ttl_hours: int = 168
    max_sources_per_claim: int = 3
    timeout_seconds: int = 5


class LLMSettings(BaseSettings):
    """LLM provider configuration."""

    provider: str = "openai"  # openai | anthropic | ollama | lmstudio | huggingface
    model: str = "gpt-4-turbo-preview"
    temperature: float = 0.1
    max_tokens: int = 2000
    fallback_model: str = "gpt-3.5-turbo"

    # Ollama settings
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama2"

    # LM Studio settings
    lmstudio_base_url: str = "http://localhost:1234/v1"
    lmstudio_api_key: str = "lm-studio"

    # HuggingFace settings
    huggingface_model: str = "microsoft/Phi-3-mini-4k-instruct"
    huggingface_device: str = "auto"
    huggingface_token: Optional[str] = None


class CacheSettings(BaseSettings):
    """Cache configuration."""

    enabled: bool = True
    backend: str = "redis"
    redis_url: str = "redis://localhost:6379/0"
    ttl: dict[str, int] = Field(
        default={
            "response_cache_hours": 24,
            "evidence_cache_hours": 168,
            "embedding_cache_hours": 720,
        }
    )


class DatabaseSettings(BaseSettings):
    """Database configuration."""

    url: str = "postgresql+asyncpg://arm:arm@localhost:5432/arm"
    pool_size: int = 10
    max_overflow: int = 20
    echo: bool = False


class LoggingSettings(BaseSettings):
    """Logging configuration."""

    level: str = "info"
    format: str = "json"
    audit_enabled: bool = True
    retention_days: int = 90
    pii_redaction: bool = True


class SecuritySettings(BaseSettings):
    """Security configuration."""

    prompt_injection_detection: bool = True
    max_prompt_length: int = 5000
    rate_limit_per_minute: int = 100
    jwt_secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60


class CircuitBreakerSettings(BaseSettings):
    """Circuit breaker configuration."""

    failure_threshold: int = 5
    timeout_seconds: int = 30
    half_open_max_calls: int = 3


class RetrySettings(BaseSettings):
    """Retry configuration."""

    max_attempts: int = 3
    initial_delay_seconds: int = 1
    max_delay_seconds: int = 8
    exponential_base: int = 2


class DegradedModeSettings(BaseSettings):
    """Degraded mode configuration."""

    enabled: bool = True
    return_unverified_on_failure: bool = True


class ResilienceSettings(BaseSettings):
    """Resilience configuration."""

    circuit_breaker: CircuitBreakerSettings = Field(default_factory=CircuitBreakerSettings)
    retry: RetrySettings = Field(default_factory=RetrySettings)
    degraded_mode: DegradedModeSettings = Field(default_factory=DegradedModeSettings)


class MonitoringSettings(BaseSettings):
    """Monitoring configuration."""

    prometheus_enabled: bool = True
    prometheus_port: int = 9090
    metrics_prefix: str = "arm_"
    health_check_interval_seconds: int = 30


class APISettings(BaseSettings):
    """API server configuration."""

    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8080"]
    )
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = Field(default=["GET", "POST"])
    cors_allow_headers: list[str] = Field(default=["*"])


class Settings(BaseSettings):
    """Main application settings."""

    msrv: MSRVSettings = Field(default_factory=MSRVSettings)
    evidence: EvidenceSettings = Field(default_factory=EvidenceSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    cache: CacheSettings = Field(default_factory=CacheSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    resilience: ResilienceSettings = Field(default_factory=ResilienceSettings)
    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)
    api: APISettings = Field(default_factory=APISettings)

    @classmethod
    def load_from_yaml(cls, config_path: str | Path) -> "Settings":
        """Load settings from YAML file."""
        config_path = Path(config_path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        with open(config_path, "r") as f:
            config_data = yaml.safe_load(f)

        return cls(**config_data)


def get_settings() -> Settings:
    """Get application settings."""
    config_path = os.getenv("ARM_CONFIG_PATH", "config/config.yaml")
    try:
        return Settings.load_from_yaml(config_path)
    except FileNotFoundError:
        # Return default settings if config file not found
        return Settings()


# Global settings instance - lazily initialized
_settings: Settings | None = None


def get_or_create_settings() -> Settings:
    """Get or create settings instance."""
    global _settings
    if _settings is None:
        _settings = get_settings()
    return _settings


# For backward compatibility
settings = get_or_create_settings()
