from __future__ import annotations

from collections.abc import Iterable

from openai import OpenAI

from src.config import Settings


class EmbeddingClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.embedding_api_key:
            raise ValueError("EMBEDDING_API_KEY is required to create embeddings")

        self.model = settings.embedding_model
        client_kwargs = {"api_key": settings.embedding_api_key}
        if settings.embedding_base_url:
            client_kwargs["base_url"] = settings.embedding_base_url
        self.client = OpenAI(**client_kwargs)

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def embed_texts(self, texts: Iterable[str]) -> list[list[float]]:
        inputs = [text for text in texts if text.strip()]
        if not inputs:
            return []

        response = self.client.embeddings.create(
            model=self.model,
            input=inputs,
        )
        ordered = sorted(response.data, key=lambda item: item.index)
        return [item.embedding for item in ordered]

