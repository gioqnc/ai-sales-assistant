from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CRM_DIR = DATA_DIR / "crm"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"
OUTPUT_DIR = DATA_DIR / "output"
CHROMA_DIR = BASE_DIR / "chroma_db"


@dataclass(frozen=True)
class Settings:
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    embedding_base_url: str
    embedding_api_key: str
    embedding_model: str
    retrieval_top_k: int
    min_retrieval_score: float


def load_settings() -> Settings:
    load_dotenv(BASE_DIR / ".env")

    return Settings(
        llm_base_url=os.getenv("LLM_BASE_URL", ""),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "deepseek-chat"),
        embedding_base_url=os.getenv("EMBEDDING_BASE_URL", ""),
        embedding_api_key=os.getenv("EMBEDDING_API_KEY", ""),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-v4"),
        retrieval_top_k=int(os.getenv("RETRIEVAL_TOP_K", "5")),
        min_retrieval_score=float(os.getenv("MIN_RETRIEVAL_SCORE", "0.25")),
    )


def missing_required_keys(settings: Settings) -> list[str]:
    missing = []
    if not settings.llm_api_key:
        missing.append("LLM_API_KEY")
    if not settings.embedding_api_key:
        missing.append("EMBEDDING_API_KEY")
    return missing

