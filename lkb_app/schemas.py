from datetime import datetime

from pydantic import BaseModel, Field

from lkb_app.models import DocumentStatus, DocumentType, PracticeArea


# --- Tag Suggestions ---


class TagSuggestion(BaseModel):
    document_type: DocumentType
    practice_area: PracticeArea
    tags: list[str] = []
    deal_matter_name: str | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)


# --- Document Upload ---


class DocumentUploadResponse(BaseModel):
    id: int
    original_filename: str
    file_type: str
    file_size_bytes: int
    status: DocumentStatus
    suggested_tags: TagSuggestion


class DocumentConfirmRequest(BaseModel):
    document_type: DocumentType
    practice_area: PracticeArea
    tags: list[str] = []
    deal_matter_name: str | None = None


# --- Document Read ---


class ChunkResponse(BaseModel):
    id: int
    chunk_index: int
    content: str
    chunk_metadata: dict = {}

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: int
    original_filename: str
    file_type: str
    file_size_bytes: int
    document_type: DocumentType
    practice_area: PracticeArea
    deal_matter_name: str | None
    tags: list[str]
    status: DocumentStatus
    chunk_count: int
    chunking_method: str | None
    uploaded_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentDetailResponse(DocumentResponse):
    chunks: list[ChunkResponse] = []


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int


# --- Search ---


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=10, ge=1, le=50)
    document_type: DocumentType | None = None
    practice_area: PracticeArea | None = None
    deal_matter_name: str | None = None


class SearchResult(BaseModel):
    document_id: int
    document_name: str
    chunk_index: int
    content: str
    relevance_score: float
    document_type: DocumentType
    practice_area: PracticeArea


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    total_results: int


# --- RAG Ask ---


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=10, ge=1, le=50)
    document_type: DocumentType | None = None
    practice_area: PracticeArea | None = None
    deal_matter_name: str | None = None


class SourceReference(BaseModel):
    document_id: int
    document_name: str
    chunk_content: str
    relevance_score: float
    document_type: DocumentType
    practice_area: PracticeArea


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: list[SourceReference]
    source_count: int


# --- Health ---


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"
