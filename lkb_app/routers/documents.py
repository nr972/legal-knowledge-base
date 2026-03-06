"""Document management API routes."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from lkb_app.config import settings
from lkb_app.database import get_db
from lkb_app.dependencies import get_embedding_provider, get_vector_store
from lkb_app.ingestion.parsers import parse_file
from lkb_app.ingestion.pipeline import process_document
from lkb_app.models import Document, DocumentStatus, DocumentType, PracticeArea
from lkb_app.retrieval.embeddings import EmbeddingProvider
from lkb_app.retrieval.vector_store import VectorStore
from lkb_app.schemas import (
    DocumentConfirmRequest,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from lkb_app.tagging.learning import record_tag_decision
from lkb_app.tagging.suggester import suggest_tags

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

_ALLOWED_EXTENSIONS = settings.allowed_extensions
_MAX_SIZE = settings.max_upload_size_mb * 1024 * 1024  # Convert to bytes


@router.post("/upload", response_model=DocumentUploadResponse)
def upload_document(
    file: UploadFile,
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    """Upload a document and get tag suggestions.

    This is step 1 of a two-step process:
    1. Upload -> get tag suggestions (this endpoint)
    2. Confirm tags -> trigger ingestion pipeline (/confirm endpoint)
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Sanitize filename: extract just the name, no path components
    original_name = Path(file.filename).name
    suffix = Path(original_name).suffix.lower()

    if suffix not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {suffix}. Allowed: {_ALLOWED_EXTENSIONS}",
        )

    # Read and validate size
    content = file.file.read()
    if len(content) > _MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_upload_size_mb}MB",
        )

    # Store with UUID filename to prevent path traversal
    stored_filename = f"{uuid.uuid4().hex}{suffix}"
    upload_path = settings.upload_path / stored_filename
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    upload_path.write_bytes(content)

    # Create document record
    doc = Document(
        filename=stored_filename,
        original_filename=original_name,
        file_type=suffix,
        file_size_bytes=len(content),
        document_type=DocumentType.OTHER,  # Placeholder until confirmed
        practice_area=PracticeArea.OTHER,
        status=DocumentStatus.PENDING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Parse and get tag suggestions
    try:
        parsed = parse_file(upload_path)
        content_preview = parsed.raw_text[:2000]
        suggestion = suggest_tags(original_name, content_preview)
    except Exception:
        suggestion = suggest_tags(original_name, "")

    return DocumentUploadResponse(
        id=doc.id,
        original_filename=original_name,
        file_type=suffix,
        file_size_bytes=len(content),
        status=doc.status,
        suggested_tags=suggestion,
    )


@router.post("/{document_id}/confirm", response_model=DocumentResponse)
def confirm_document(
    document_id: int,
    request: DocumentConfirmRequest,
    db: Session = Depends(get_db),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    vector_store: VectorStore = Depends(get_vector_store),
) -> DocumentResponse:
    """Confirm metadata tags and trigger the ingestion pipeline.

    Step 2 of the upload flow: user confirms/edits the suggested tags,
    then we chunk, embed, and store the document.
    """
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != DocumentStatus.PENDING:
        raise HTTPException(
            status_code=400,
            detail=f"Document is not pending confirmation (status: {doc.status.value})",
        )

    # Update metadata from user confirmation
    doc.document_type = request.document_type
    doc.practice_area = request.practice_area
    doc.tags = request.tags
    doc.deal_matter_name = request.deal_matter_name
    db.commit()

    # Record the tag decision for learning
    try:
        parsed = parse_file(settings.upload_path / doc.filename)
        content_preview = parsed.raw_text[:500]
    except Exception:
        content_preview = ""

    record_tag_decision(
        db=db,
        document_id=doc.id,
        suggested=suggest_tags(doc.original_filename, content_preview),
        accepted_document_type=request.document_type.value,
        accepted_practice_area=request.practice_area.value,
        accepted_tags=request.tags,
        accepted_deal_matter_name=request.deal_matter_name,
        content_preview=content_preview,
    )

    # Run ingestion pipeline
    process_document(
        db=db,
        document=doc,
        embedding_provider=embedding_provider,
        vector_store=vector_store,
    )

    db.refresh(doc)
    return DocumentResponse.model_validate(doc)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    document_type: DocumentType | None = None,
    practice_area: PracticeArea | None = None,
    status: DocumentStatus | None = None,
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    """List all documents with optional filters."""
    query = select(Document).order_by(Document.uploaded_at.desc())

    if document_type:
        query = query.where(Document.document_type == document_type)
    if practice_area:
        query = query.where(Document.practice_area == practice_area)
    if status:
        query = query.where(Document.status == status)

    docs = db.execute(query).scalars().all()
    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(d) for d in docs],
        total=len(docs),
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """Get a document with its chunks."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentDetailResponse.model_validate(doc)


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    vector_store: VectorStore = Depends(get_vector_store),
) -> dict:
    """Delete a document, its chunks, and vector embeddings."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from vector store
    vector_store.delete_by_document(document_id)

    # Delete the stored file
    file_path = settings.upload_path / doc.filename
    if file_path.exists():
        file_path.unlink()

    # Delete from DB (cascades to chunks)
    db.delete(doc)
    db.commit()

    return {"detail": f"Document '{doc.original_filename}' deleted"}
