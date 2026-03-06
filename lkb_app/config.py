from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    # API keys
    anthropic_api_key: str = ""

    # Database
    database_url: str = "sqlite:///data/lkb.db"

    # ChromaDB
    chroma_persist_dir: str = "data/chroma"

    # File uploads
    upload_dir: str = "data/uploads"
    max_upload_size_mb: int = 50
    allowed_extensions: set[str] = {".pdf", ".docx", ".txt", ".md"}

    # Embedding
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_provider: str = "sentence-transformers"  # or "voyage"

    # Chunking
    chunk_max_size: int = 1500
    chunk_overlap: int = 200
    claude_chunking_threshold: int = 50_000

    # RAG
    rag_top_k: int = 10
    claude_model: str = "claude-sonnet-4-20250514"

    @property
    def upload_path(self) -> Path:
        return Path(self.upload_dir)

    @property
    def chroma_path(self) -> Path:
        return Path(self.chroma_persist_dir)


settings = Settings()
