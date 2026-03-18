"""LLM Provider Factory for multiple LLM backends."""
from abc import ABC, abstractmethod
from typing import Any, Optional

from langchain.prompts import ChatPromptTemplate
from langchain_community.chat_models import ChatOllama
from langchain_openai import ChatOpenAI

from arm.config.settings import settings


class BaseLLMProvider(ABC):
    """Base class for LLM providers."""

    @abstractmethod
    def get_chat_model(self) -> Any:
        """Get the chat model instance."""
        pass

    @abstractmethod
    async def invoke(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the model with a prompt."""
        pass

    @abstractmethod
    async def invoke_json(self, prompt: str, system_prompt: Optional[str] = None) -> dict:
        """Invoke the model and parse JSON response."""
        pass


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API provider."""

    def __init__(self) -> None:
        """Initialize OpenAI provider."""
        self.model = settings.llm.model
        self.temperature = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens

        self.llm = ChatOpenAI(
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

    def get_chat_model(self) -> Any:
        """Get the chat model instance."""
        return self.llm

    async def invoke(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the model with a prompt."""
        if system_prompt:
            messages = [
                ("system", system_prompt),
                ("human", prompt),
            ]
        else:
            messages = [("human", prompt)]

        chat_prompt = ChatPromptTemplate.from_messages(messages)
        chain = chat_prompt | self.llm
        response = await chain.ainvoke({})
        return response.content.strip()

    async def invoke_json(self, prompt: str, system_prompt: Optional[str] = None) -> dict:
        """Invoke the model and parse JSON response."""
        import json
        import re

        content = await self.invoke(prompt, system_prompt)

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            content = json_match.group(0)

        return json.loads(content)


class OllamaProvider(BaseLLMProvider):
    """Ollama local model provider."""

    def __init__(self, model: Optional[str] = None, base_url: Optional[str] = None) -> None:
        """Initialize Ollama provider.

        Args:
            model: Model name (e.g., 'llama2', 'mistral')
            base_url: Ollama server URL (default: http://localhost:11434)
        """
        self.model = model or settings.llm.model or "llama2"
        self.base_url = base_url or "http://localhost:11434"
        self.temperature = settings.llm.temperature

        self.llm = ChatOllama(
            model=self.model,
            base_url=self.base_url,
            temperature=self.temperature,
        )

    def get_chat_model(self) -> Any:
        """Get the chat model instance."""
        return self.llm

    async def invoke(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the model with a prompt."""
        if system_prompt:
            messages = [
                ("system", system_prompt),
                ("human", prompt),
            ]
        else:
            messages = [("human", prompt)]

        chat_prompt = ChatPromptTemplate.from_messages(messages)
        chain = chat_prompt | self.llm
        response = await chain.ainvoke({})
        return response.content.strip()

    async def invoke_json(self, prompt: str, system_prompt: Optional[str] = None) -> dict:
        """Invoke the model and parse JSON response."""
        import json
        import re

        content = await self.invoke(prompt, system_prompt)

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            content = json_match.group(0)

        return json.loads(content)


class LMStudioProvider(BaseLLMProvider):
    """LM Studio local model provider (OpenAI-compatible API)."""

    def __init__(
        self,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: str = "lm-studio",
    ) -> None:
        """Initialize LM Studio provider.

        Args:
            model: Model name (LM Studio loads one model at a time)
            base_url: LM Studio server URL (default: http://localhost:1234/v1)
            api_key: API key (LM Studio uses any key, default: 'lm-studio')
        """
        self.model = model or "local-model"
        self.base_url = base_url or "http://localhost:1234/v1"
        self.api_key = api_key
        self.temperature = settings.llm.temperature

        self.llm = ChatOpenAI(
            model=self.model,
            base_url=self.base_url,
            api_key=self.api_key,
            temperature=self.temperature,
        )

    def get_chat_model(self) -> Any:
        """Get the chat model instance."""
        return self.llm

    async def invoke(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the model with a prompt."""
        if system_prompt:
            messages = [
                ("system", system_prompt),
                ("human", prompt),
            ]
        else:
            messages = [("human", prompt)]

        chat_prompt = ChatPromptTemplate.from_messages(messages)
        chain = chat_prompt | self.llm
        response = await chain.ainvoke({})
        return response.content.strip()

    async def invoke_json(self, prompt: str, system_prompt: Optional[str] = None) -> dict:
        """Invoke the model and parse JSON response."""
        import json
        import re

        content = await self.invoke(prompt, system_prompt)

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            content = json_match.group(0)

        return json.loads(content)


class HuggingFaceProvider(BaseLLMProvider):
    """HuggingFace Transformers local model provider."""

    def __init__(
        self,
        model: str = "microsoft/Phi-3-mini-4k-instruct",
        device: str = "auto",
    ) -> None:
        """Initialize HuggingFace provider.

        Args:
            model: Model name or path
            device: Device to load model on ('cpu', 'cuda', 'auto')
        """
        self.model_name = model
        self.device = device
        self._llm = None

    def _load_model(self) -> None:
        """Lazy load the model."""
        if self._llm is None:
            try:
                from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace

                # Use HuggingFace Inference API (requires token)
                # Or use local model with transformers
                try:
                    # Try remote endpoint first
                    self._llm = HuggingFaceEndpoint(
                        repo_id=self.model_name,
                        temperature=settings.llm.temperature,
                        max_new_tokens=settings.llm.max_tokens,
                    )
                    self._llm = ChatHuggingFace(llm=self._llm)
                except Exception:
                    # Fall back to local transformers
                    from langchain_community.llms import HuggingFacePipeline
                    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

                    tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                    model = AutoModelForCausalLM.from_pretrained(
                        self.model_name,
                        device_map=self.device,
                        torch_dtype="auto",
                    )

                    pipe = pipeline(
                        "text-generation",
                        model=model,
                        tokenizer=tokenizer,
                        max_new_tokens=settings.llm.max_tokens,
                        temperature=settings.llm.temperature,
                    )

                    self._llm = HuggingFacePipeline(pipeline=pipe)
            except ImportError:
                raise ImportError(
                    "Please install huggingface dependencies: "
                    "pip install langchain-huggingface transformers torch accelerate"
                )

    def get_chat_model(self) -> Any:
        """Get the chat model instance."""
        self._load_model()
        return self._llm

    async def invoke(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the model with a prompt."""
        self._load_model()

        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        else:
            full_prompt = prompt

        # For HuggingFace, we use sync call in async wrapper
        import asyncio

        response = await asyncio.to_thread(self._llm.invoke, full_prompt)
        return response.strip()

    async def invoke_json(self, prompt: str, system_prompt: Optional[str] = None) -> dict:
        """Invoke the model and parse JSON response."""
        import json
        import re

        content = await self.invoke(prompt, system_prompt)

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            content = json_match.group(0)

        return json.loads(content)


def get_llm_provider(provider_name: Optional[str] = None) -> BaseLLMProvider:
    """Get LLM provider instance.

    Args:
        provider_name: Provider name ('openai', 'ollama', 'lmstudio', 'huggingface')
                      If None, uses config setting

    Returns:
        LLM provider instance

    Raises:
        ValueError: If provider is not supported
    """
    provider = provider_name or settings.llm.provider

    if provider == "openai":
        return OpenAIProvider()
    elif provider == "ollama":
        return OllamaProvider()
    elif provider == "lmstudio":
        return LMStudioProvider()
    elif provider == "huggingface":
        return HuggingFaceProvider()
    else:
        raise ValueError(
            f"Unsupported provider: {provider}. "
            "Supported providers: openai, ollama, lmstudio, huggingface"
        )


# Convenience functions
def get_openai() -> OpenAIProvider:
    """Get OpenAI provider."""
    return OpenAIProvider()


def get_ollama(model: Optional[str] = None) -> OllamaProvider:
    """Get Ollama provider."""
    return OllamaProvider(model=model)


def get_lmstudio(base_url: Optional[str] = None) -> LMStudioProvider:
    """Get LM Studio provider."""
    return LMStudioProvider(base_url=base_url)


def get_huggingface(model: str = "microsoft/Phi-3-mini-4k-instruct") -> HuggingFaceProvider:
    """Get HuggingFace provider."""
    return HuggingFaceProvider(model=model)
