"""OpenRouter API provider."""

from __future__ import annotations

import asyncio
from typing import AsyncIterator

from openai import OpenAI

from agent.providers.base import BaseLLMProvider


class OpenRouterProvider(BaseLLMProvider):
    """Uses the OpenAI-compatible OpenRouter API."""

    def __init__(
        self,
        api_key: str,
        model: str = "deepseek/deepseek-chat",
        base_url: str = "https://openrouter.ai/api/v1",
    ):
        self._api_key = api_key
        self._model = model
        self._base_url = base_url
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def model_name(self) -> str:
        return self._model

    async def generate(
        self,
        messages: list[dict],
        temperature: float = 0.3,
    ) -> str:
        def _sync() -> str:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                extra_headers={
                    "HTTP-Referer": "http://localhost",
                    "X-Title": "NeuroAgent",
                },
            )
            return resp.choices[0].message.content or ""

        return await asyncio.to_thread(_sync)

    async def generate_stream(
        self,
        messages: list[dict],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        def _sync_stream():
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                stream=True,
                temperature=temperature,
                extra_headers={
                    "HTTP-Referer": "http://localhost",
                    "X-Title": "NeuroAgent",
                },
            )
            tokens = []
            for chunk in resp:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    tokens.append(delta.content)
            return tokens

        tokens = await asyncio.to_thread(_sync_stream)
        for t in tokens:
            yield t
