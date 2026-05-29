from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import chromadb

from src.config import CHROMA_DIR, Settings, load_settings
from src.embeddings import EmbeddingClient
from src.text_splitter import KnowledgeChunk, load_knowledge_chunks


COLLECTION_NAME = "salespilot_knowledge"
BATCH_SIZE = 32


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    source: str
    title: str
    content: str
    score: float
    distance: float


class KnowledgeStore:
    def __init__(
        self,
        settings: Settings,
        embedding_client: EmbeddingClient | None = None,
    ) -> None:
        self.settings = settings
        self.embedding_client = embedding_client or EmbeddingClient(settings)
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def build_if_needed(self, rebuild: bool = False) -> int:
        if rebuild:
            self.client.delete_collection(COLLECTION_NAME)
            self.collection = self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )

        if self.collection.count() > 0:
            return self.collection.count()

        chunks = load_knowledge_chunks()
        if not chunks:
            raise ValueError("No knowledge chunks found")

        for batch in _batched(chunks, BATCH_SIZE):
            documents = [chunk.content for chunk in batch]
            embeddings = self.embedding_client.embed_texts(documents)
            self.collection.add(
                ids=[chunk.chunk_id for chunk in batch],
                documents=documents,
                embeddings=embeddings,
                metadatas=[chunk.metadata() for chunk in batch],
            )

        return self.collection.count()

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        clean_query = query.strip()
        if not clean_query:
            return []

        if self.collection.count() == 0:
            self.build_if_needed()

        query_embedding = self.embedding_client.embed_text(clean_query)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k or self.settings.retrieval_top_k,
            include=["documents", "metadatas", "distances"],
        )
        return _parse_query_results(results)


def build_or_load_knowledge_store(
    settings: Settings | None = None,
    rebuild: bool = False,
) -> KnowledgeStore:
    active_settings = settings or load_settings()
    store = KnowledgeStore(active_settings)
    store.build_if_needed(rebuild=rebuild)
    return store


def retrieve(
    query: str,
    top_k: int | None = None,
    settings: Settings | None = None,
) -> list[RetrievedChunk]:
    store = build_or_load_knowledge_store(settings=settings)
    return store.retrieve(query, top_k=top_k)


def _parse_query_results(results: dict[str, Any]) -> list[RetrievedChunk]:
    documents = _first(results.get("documents", []))
    metadatas = _first(results.get("metadatas", []))
    distances = _first(results.get("distances", []))

    retrieved: list[RetrievedChunk] = []
    for document, metadata, distance in zip(documents, metadatas, distances):
        numeric_distance = float(distance)
        retrieved.append(
            RetrievedChunk(
                chunk_id=str(metadata.get("chunk_id", "")),
                source=str(metadata.get("source", "")),
                title=str(metadata.get("title", "")),
                content=str(document),
                score=_distance_to_score(numeric_distance),
                distance=numeric_distance,
            )
        )
    return retrieved


def _distance_to_score(distance: float) -> float:
    return max(0.0, min(1.0, 1.0 - distance))


def _first(value: list[Any]) -> list[Any]:
    if not value:
        return []
    return value[0]


def _batched(items: list[KnowledgeChunk], batch_size: int) -> list[list[KnowledgeChunk]]:
    return [items[index : index + batch_size] for index in range(0, len(items), batch_size)]

