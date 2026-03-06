# CLAUDE.md — Legal Knowledge Base

## Project Summary

RAG-powered legal knowledge base for institutional memory. Legal teams upload documents (memos, deal summaries, playbooks, policies) and ask natural-language questions. The system retrieves relevant chunks and synthesizes answers with source citations using Claude.

## Architecture

- **API-first:** FastAPI backend handles all logic (ingestion, retrieval, RAG synthesis)
- **Frontend:** Streamlit thin client calls the API via HTTP
- **Vector DB:** ChromaDB for semantic search (embedded, no separate server for prototype)
- **Metadata DB:** SQLAlchemy ORM with SQLite (designed for PostgreSQL migration)
- **Embeddings:** Sentence-transformers or similar for document vectorization
- **LLM:** Anthropic API (Claude) for answer synthesis from retrieved context

## Package Naming

This project uses prefixed package names to avoid collisions across the portfolio:

| Directory | Purpose |
|---|---|
| `lkb_app/` | FastAPI backend |
| `lkb_frontend/` | Streamlit frontend |

Entry points:
- Backend: `uvicorn lkb_app.main:app`
- Frontend: `streamlit run lkb_frontend/app.py`

## Tech Stack

- Python 3.11+, FastAPI, Pydantic v2
- SQLAlchemy 2.0 (mapped_column, DeclarativeBase)
- ChromaDB for vector storage
- Anthropic SDK for Claude API
- PyMuPDF/pdfplumber for PDF, python-docx for Word
- Streamlit for frontend
- pytest for testing
- Docker + Railway for deployment

## Coding Conventions

- Type hints on all function signatures
- Pydantic models for all request/response validation
- SQLAlchemy 2.0 style with dependency injection for DB sessions
- Keep modules small and focused
- Input validation at API boundaries; trust internal code
- No over-engineering — minimum complexity for current task

## Security Considerations

- Sanitize all uploaded filenames (prevent path traversal)
- Validate file types and sizes on upload
- Never expose raw file paths to the frontend
- Use parameterized queries (SQLAlchemy ORM handles this)
- Store API keys in environment variables only, never in code
- Rate limit API endpoints in production
- Uploaded documents stored outside the web root
- No real company data in sample files — synthetic only

## Project Structure (Target)

```
legal-knowledge-base/
  lkb_app/
    __init__.py
    main.py              # FastAPI app and routes
    config.py            # Settings via pydantic-settings
    models.py            # SQLAlchemy models (document metadata)
    schemas.py           # Pydantic request/response models
    ingestion/
      __init__.py
      pipeline.py        # Document processing pipeline
      parsers.py         # PDF, DOCX, TXT parsers
      chunker.py         # Text chunking strategies
    retrieval/
      __init__.py
      embeddings.py      # Embedding generation
      vector_store.py    # ChromaDB operations
      search.py          # Semantic search interface
    synthesis/
      __init__.py
      rag.py             # RAG answer generation with Claude
    database.py          # SQLAlchemy engine and session
  lkb_frontend/
    app.py               # Streamlit main app
    pages/               # Streamlit multi-page app
  data/
    sample/              # Synthetic example documents
  tests/
    conftest.py
    test_ingestion.py
    test_retrieval.py
    test_api.py
  start.sh
  start.bat
  Dockerfile
  Dockerfile.railway
  docker-compose.yml
  railway.json
  railway_start.sh
  pyproject.toml
  README.md
  CLAUDE.md
  LICENSE
  .gitignore
  .env.example
```

## Dependencies Classification

**Core (required at runtime):**
fastapi, uvicorn, sqlalchemy, pydantic, pydantic-settings, anthropic, chromadb, sentence-transformers, python-docx, pymupdf, streamlit, requests, python-multipart

**Dev (testing/linting only):**
pytest, pytest-asyncio, httpx, ruff

## Deployment

- Three-tier access: hosted URL, `./start.sh`, `docker compose up`
- Startup scripts handle both API and frontend in one command
- Railway deployment via single container running both services
- `.env.example` documents all required environment variables

## References

- See `PROJECT.md` for full project spec and portfolio context
- See `PORTFOLIO_STANDARDS.md` for cross-portfolio patterns
- See `PACKAGE_NAMING.md` for module naming rationale
