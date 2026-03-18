"""Tests for LLM provider factory."""
import pytest

from arm.llm import (
    HuggingFaceProvider,
    LMStudioProvider,
    OllamaProvider,
    OpenAIProvider,
    get_llm_provider,
    get_huggingface,
    get_lmstudio,
    get_ollama,
    get_openai,
)


class TestProviderFactory:
    """Test LLM provider factory."""

    def test_get_openai_provider(self):
        """Test getting OpenAI provider."""
        provider = get_openai()
        assert isinstance(provider, OpenAIProvider)

    def test_get_ollama_provider(self):
        """Test getting Ollama provider."""
        provider = get_ollama()
        assert isinstance(provider, OllamaProvider)
        assert provider.model == "llama2"

    def test_get_ollama_provider_custom_model(self):
        """Test getting Ollama provider with custom model."""
        provider = get_ollama(model="mistral")
        assert isinstance(provider, OllamaProvider)
        assert provider.model == "mistral"

    def test_get_lmstudio_provider(self):
        """Test getting LM Studio provider."""
        provider = get_lmstudio()
        assert isinstance(provider, LMStudioProvider)
        assert provider.base_url == "http://localhost:1234/v1"

    def test_get_lmstudio_provider_custom_url(self):
        """Test getting LM Studio provider with custom URL."""
        provider = get_lmstudio(base_url="http://localhost:5000/v1")
        assert isinstance(provider, LMStudioProvider)
        assert provider.base_url == "http://localhost:5000/v1"

    def test_get_huggingface_provider(self):
        """Test getting HuggingFace provider."""
        provider = get_huggingface()
        assert isinstance(provider, HuggingFaceProvider)
        assert "Phi-3" in provider.model_name

    def test_get_provider_from_settings(self):
        """Test getting provider from settings."""
        # This uses whatever is configured in settings
        provider = get_llm_provider()
        assert provider is not None

    def test_get_provider_explicit_openai(self):
        """Test getting provider explicitly."""
        provider = get_llm_provider("openai")
        assert isinstance(provider, OpenAIProvider)

    def test_get_provider_explicit_ollama(self):
        """Test getting Ollama provider explicitly."""
        provider = get_llm_provider("ollama")
        assert isinstance(provider, OllamaProvider)

    def test_get_provider_explicit_lmstudio(self):
        """Test getting LM Studio provider explicitly."""
        provider = get_llm_provider("lmstudio")
        assert isinstance(provider, LMStudioProvider)

    def test_get_provider_explicit_huggingface(self):
        """Test getting HuggingFace provider explicitly."""
        provider = get_llm_provider("huggingface")
        assert isinstance(provider, HuggingFaceProvider)

    def test_get_provider_invalid(self):
        """Test getting invalid provider raises error."""
        with pytest.raises(ValueError, match="Unsupported provider"):
            get_llm_provider("invalid_provider")


class TestOllamaProvider:
    """Test Ollama provider specific functionality."""

    @pytest.fixture
    def provider(self):
        """Create Ollama provider for testing."""
        return OllamaProvider(model="llama2")

    def test_initialization(self, provider):
        """Test Ollama provider initialization."""
        assert provider.model == "llama2"
        assert provider.base_url == "http://localhost:11434"

    def test_get_chat_model(self, provider):
        """Test getting chat model."""
        model = provider.get_chat_model()
        assert model is not None

    @pytest.mark.asyncio
    async def test_invoke(self, provider):
        """Test invoking Ollama (requires Ollama running)."""
        # This test will fail if Ollama is not running
        # Skip in CI or when Ollama not available
        try:
            result = await provider.invoke("Say hello", "You are a helpful assistant")
            assert isinstance(result, str)
            assert len(result) > 0
        except Exception:
            pytest.skip("Ollama not running or model not available")


class TestLMStudioProvider:
    """Test LM Studio provider specific functionality."""

    @pytest.fixture
    def provider(self):
        """Create LM Studio provider for testing."""
        return LMStudioProvider()

    def test_initialization(self, provider):
        """Test LM Studio provider initialization."""
        assert provider.base_url == "http://localhost:1234/v1"
        assert provider.api_key == "lm-studio"

    def test_custom_api_key(self):
        """Test custom API key."""
        provider = LMStudioProvider(api_key="custom-key")
        assert provider.api_key == "custom-key"

    def test_get_chat_model(self, provider):
        """Test getting chat model."""
        model = provider.get_chat_model()
        assert model is not None

    @pytest.mark.asyncio
    async def test_invoke(self, provider):
        """Test invoking LM Studio (requires LM Studio running)."""
        try:
            result = await provider.invoke("Say hello", "You are a helpful assistant")
            assert isinstance(result, str)
            assert len(result) > 0
        except Exception:
            pytest.skip("LM Studio not running or model not loaded")


class TestHuggingFaceProvider:
    """Test HuggingFace provider specific functionality."""

    @pytest.fixture
    def provider(self):
        """Create HuggingFace provider for testing."""
        return HuggingFaceProvider(model="microsoft/Phi-3-mini-4k-instruct")

    def test_initialization(self, provider):
        """Test HuggingFace provider initialization."""
        assert "Phi-3" in provider.model_name
        assert provider.device == "auto"

    def test_custom_model(self):
        """Test custom model."""
        provider = HuggingFaceProvider(model="meta-llama/Llama-2-7b-chat-hf")
        assert provider.model_name == "meta-llama/Llama-2-7b-chat-hf"

    def test_custom_device(self):
        """Test custom device."""
        provider = HuggingFaceProvider(model="test-model", device="cuda")
        assert provider.device == "cuda"

    @pytest.mark.asyncio
    async def test_invoke(self, provider):
        """Test invoking HuggingFace (requires model download or API token)."""
        try:
            result = await provider.invoke("Say hello", "You are a helpful assistant")
            assert isinstance(result, str)
            assert len(result) > 0
        except Exception:
            pytest.skip("HuggingFace model not available or token not set")


class TestProviderCompatibility:
    """Test that all providers have compatible interfaces."""

    @pytest.fixture
    def providers(self):
        """Get all provider types."""
        return {
            "openai": get_openai(),
            "ollama": get_ollama(),
            "lmstudio": get_lmstudio(),
            "huggingface": get_huggingface(),
        }

    def test_all_have_get_chat_model(self, providers):
        """Test all providers have get_chat_model method."""
        for name, provider in providers.items():
            assert hasattr(provider, "get_chat_model")
            assert callable(getattr(provider, "get_chat_model"))

    def test_all_have_invoke(self, providers):
        """Test all providers have invoke method."""
        for name, provider in providers.items():
            assert hasattr(provider, "invoke")
            assert callable(getattr(provider, "invoke"))

    def test_all_have_invoke_json(self, providers):
        """Test all providers have invoke_json method."""
        for name, provider in providers.items():
            assert hasattr(provider, "invoke_json")
            assert callable(getattr(provider, "invoke_json"))
