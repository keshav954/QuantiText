"""
Gemini LLM provider — cloud-based, high-quality reasoning.

Uses langchain-google-genai under the hood. Best for:
- Complex multi-step reasoning
- Grounding checks
- When local models produce low-quality output

Cost: per-token billing via Google AI API.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator

from app.core.config import settings
from app.services.llm.base import LLMProvider, LLMResponse, TaskType

log = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Google Gemini provider via LangChain."""

    def __init__(self) -> None:
        self._model_name = settings.LLM_MODEL
        self._api_key = settings.GEMINI_API_KEY
        self._llm_cache: dict[tuple, object] = {}

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def is_available(self) -> bool:
        return bool(self._api_key)

    def _get_llm(
        self,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        task_type: TaskType = TaskType.GENERAL,
    ):
        """Lazy-init and cache the LangChain Gemini LLM with fast interactive timeouts."""
        model_lower = (self._model_name or "").lower()
        disable_thinking = (
            "flash" in model_lower
            and "lite" not in model_lower
            and task_type in (TaskType.SQL_GENERATION, TaskType.TEXT_EXPLANATION, TaskType.GENERAL)
        )
        cache_key = (round(temperature, 3), max_tokens, disable_thinking)
        if cache_key in self._llm_cache:
            return self._llm_cache[cache_key]

        from langchain_google_genai import ChatGoogleGenerativeAI

        kwargs: dict = {
            "model": self._model_name,
            "google_api_key": self._api_key,
            "temperature": temperature,
            "max_output_tokens": max_tokens,
            "timeout": 9.0,
            "max_retries": 0,
        }
        if disable_thinking:
            kwargs["thinking_budget"] = 0

        llm = ChatGoogleGenerativeAI(**kwargs)
        self._llm_cache[cache_key] = llm
        return llm

    def _build_messages(
        self,
        prompt: str,
        system_prompt: str | None = None,
        context: list[dict] | None = None,
    ) -> list:
        """Build LangChain message list from our standard format."""
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        if context:
            for msg in context:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if role == "user":
                    messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    messages.append(AIMessage(content=content))
                elif role == "system":
                    messages.append(SystemMessage(content=content))
        messages.append(HumanMessage(content=prompt))
        return messages

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        context: list[dict] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        task_type: TaskType = TaskType.GENERAL,
    ) -> LLMResponse:
        """Generate a response using Gemini."""
        llm = self._get_llm(temperature=temperature, max_tokens=max_tokens, task_type=task_type)
        messages = self._build_messages(prompt, system_prompt, context)

        start = time.monotonic()
        response = await llm.ainvoke(messages)
        latency = (time.monotonic() - start) * 1000

        # Extract token usage if available
        usage = getattr(response, "usage_metadata", {}) or {}
        prompt_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else 0
        completion_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else 0

        raw_content = response.content
        if isinstance(raw_content, str):
            text_val = raw_content
        elif isinstance(raw_content, list):
            text_val = "".join(
                b.get("text", "") if isinstance(b, dict) else str(b) for b in raw_content
            )
        else:
            text_val = str(raw_content)

        return LLMResponse(
            text=text_val,
            model=self._model_name,
            provider=self.provider_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_ms=round(latency, 2),
        )

    async def generate_sql(
        self,
        question: str,
        *,
        schema_context: str = "",
        glossary_context: str = "",
        examples: list[dict] | None = None,
        dialect: str = "postgresql",
    ) -> LLMResponse:
        """Generate SQL from natural language using Gemini."""
        from app.services.llm.prompts import (
            FEW_SHOT_HEADER,
            FEW_SHOT_TEMPLATE,
            NL2SQL_SYSTEM,
            NL2SQL_USER,
        )

        # Build few-shot section
        few_shot_section = ""
        if examples:
            few_shot_section = FEW_SHOT_HEADER
            for ex in examples[:5]:  # Cap at 5 examples
                few_shot_section += FEW_SHOT_TEMPLATE.format(question=ex["question"], sql=ex["sql"])

        user_prompt = NL2SQL_USER.format(
            schema_context=schema_context or "None provided.",
            glossary_context=glossary_context or "None provided.",
            few_shot_section=few_shot_section,
            question=question,
        )

        res = await self.generate(
            user_prompt,
            system_prompt=NL2SQL_SYSTEM,
            temperature=0.0,  # Deterministic SQL generation
            max_tokens=1024,
            task_type=TaskType.SQL_GENERATION,
        )
        raw_sql = res.text.strip()
        if raw_sql.startswith("```"):
            lines = raw_sql.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw_sql = "\n".join(lines).strip()

        return LLMResponse(
            text=raw_sql,
            model=res.model,
            provider=res.provider,
            prompt_tokens=res.prompt_tokens,
            completion_tokens=res.completion_tokens,
            total_tokens=res.total_tokens,
            latency_ms=res.latency_ms,
            metadata=res.metadata,
        )

    async def stream(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        context: list[dict] | None = None,
        temperature: float = 0.3,
        task_type: TaskType = TaskType.GENERAL,
    ) -> AsyncIterator[str]:
        """Stream tokens from Gemini."""
        llm = self._get_llm(temperature=temperature, task_type=task_type)
        messages = self._build_messages(prompt, system_prompt, context)

        async for chunk in llm.astream(messages):
            if chunk.content:
                yield chunk.content
