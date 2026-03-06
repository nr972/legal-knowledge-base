import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lkb_app.database import Base


class DocumentType(str, enum.Enum):
    MEMO = "memo"
    DEAL_SUMMARY = "deal_summary"
    PLAYBOOK = "playbook"
    POLICY = "policy"
    FAQ = "faq"
    OPINION = "opinion"
    OTHER = "other"


class PracticeArea(str, enum.Enum):
    COMMERCIAL = "commercial"
    PRIVACY = "privacy"
    IP = "ip"
    EMPLOYMENT = "employment"
    CORPORATE = "corporate"
    LITIGATION = "litigation"
    REGULATORY = "regulatory"
    OTHER = "other"


class DocumentStatus(str, enum.Enum):
    PENDING = "pending"  # Uploaded, awaiting tag confirmation
    PROCESSING = "processing"  # Chunking/embedding in progress
    READY = "ready"  # Fully ingested and searchable
    ERROR = "error"  # Processing failed


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255))  # UUID-based stored filename
    original_filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))  # .pdf, .docx, .txt, .md
    file_size_bytes: Mapped[int] = mapped_column(Integer)

    document_type: Mapped[DocumentType] = mapped_column(Enum(DocumentType))
    practice_area: Mapped[PracticeArea] = mapped_column(Enum(PracticeArea))
    deal_matter_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[list] = mapped_column(JSON, default=list)

    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus), default=DocumentStatus.PENDING
    )
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    chunking_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    chunk_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    embedding_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    document: Mapped["Document"] = relationship(back_populates="chunks")


class TagSuggestionHistory(Base):
    __tablename__ = "tag_suggestion_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )

    document_type_suggested: Mapped[str | None] = mapped_column(String(50), nullable=True)
    document_type_accepted: Mapped[str] = mapped_column(String(50))
    practice_area_suggested: Mapped[str | None] = mapped_column(String(50), nullable=True)
    practice_area_accepted: Mapped[str] = mapped_column(String(50))
    tags_suggested: Mapped[list] = mapped_column(JSON, default=list)
    tags_accepted: Mapped[list] = mapped_column(JSON, default=list)
    deal_matter_name_suggested: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deal_matter_name_accepted: Mapped[str | None] = mapped_column(String(255), nullable=True)

    document_content_preview: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
