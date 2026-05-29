from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from src.config import KNOWLEDGE_DIR


DEFAULT_CHUNK_SIZE = 700
DEFAULT_CHUNK_OVERLAP = 100


@dataclass(frozen=True)
class KnowledgeChunk:
    chunk_id: str
    source: str
    title: str
    content: str

    def metadata(self) -> dict[str, str | int]:
        return {
            "chunk_id": self.chunk_id,
            "source": self.source,
            "title": self.title,
            "char_count": len(self.content),
        }


def load_knowledge_chunks(
    knowledge_dir: Path = KNOWLEDGE_DIR,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[KnowledgeChunk]:
    chunks: list[KnowledgeChunk] = []
    for path in sorted(knowledge_dir.glob("*.md")):
        chunks.extend(
            split_markdown_file(
                path,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
        )
    return chunks


def split_markdown_file(
    path: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[KnowledgeChunk]:
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []

    sections = _split_sections(text)
    chunks: list[KnowledgeChunk] = []
    sequence = 1

    for title, section_text in sections:
        normalized = _normalize_whitespace(section_text)
        if not normalized:
            continue

        for piece in _chunk_text(normalized, chunk_size, chunk_overlap):
            chunk_id = f"{path.stem}_{sequence:03d}"
            chunks.append(
                KnowledgeChunk(
                    chunk_id=chunk_id,
                    source=path.name,
                    title=title,
                    content=piece,
                )
            )
            sequence += 1

    return chunks


def _split_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    current_title = "文档概览"
    current_lines: list[str] = []

    for line in text.splitlines():
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading and current_lines:
            sections.append((current_title, current_lines))
            current_title = heading.group(2).strip()
            current_lines = [line]
        else:
            if heading:
                current_title = heading.group(2).strip()
            current_lines.append(line)

    if current_lines:
        sections.append((current_title, current_lines))

    return [(title, "\n".join(lines)) for title, lines in sections]


def _normalize_whitespace(text: str) -> str:
    lines = [line.rstrip() for line in text.splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            paragraph_break = text.rfind("\n\n", start, end)
            sentence_break = max(
                text.rfind("。", start, end),
                text.rfind("；", start, end),
                text.rfind("，", start, end),
            )
            split_at = max(paragraph_break, sentence_break)
            if split_at > start + chunk_size // 2:
                end = split_at + 1

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(text):
            break
        start = max(0, end - chunk_overlap)

    return chunks

