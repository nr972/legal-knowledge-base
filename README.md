# Legal Knowledge Base

RAG-powered institutional memory for legal teams. Upload legal documents (memos, deal summaries, playbooks, policies) and ask natural-language questions to get answers with source citations.

## Getting Started

### Option 1: Hosted Version
> Coming soon — a hosted instance will be available at a public URL.

### Option 2: Run Locally (Recommended)

**Prerequisites:** Python 3.11+ and an [Anthropic API key](https://console.anthropic.com/).

```bash
# Clone the repo
git clone https://github.com/your-username/legal-knowledge-base.git
cd legal-knowledge-base

# Launch (installs everything automatically on first run)
./start.sh        # macOS/Linux
start.bat         # Windows
```

The app will open in your browser. Add your Anthropic API key to the `.env` file when prompted.

### Option 3: Docker

```bash
# Set your API key
echo "ANTHROPIC_API_KEY=your-key-here" > .env

# Launch
docker compose up
```

- Frontend: http://localhost:8501
- API Docs: http://localhost:8000/docs

## Deploy Your Own

### Railway (One-Click Cloud Deploy)

1. Fork this repo
2. Create a new project on [Railway](https://railway.app)
3. Connect your forked repo
4. Add the `ANTHROPIC_API_KEY` environment variable
5. Deploy

## Features

- **Natural-language Q&A** — Ask questions about your legal knowledge base and get answers with source citations and relevance scores
- **Smart document upload** — Upload PDF, DOCX, TXT, or Markdown files with AI-powered metadata suggestions
- **3-tier hybrid chunking** — Document structure detection, Claude-based segmentation, and embedding-based boundary detection for optimal retrieval
- **Learning tag system** — Auto-suggests document type, practice area, and tags; learns from your corrections over time
- **Semantic search** — Find relevant documents by meaning, not just keywords
- **Metadata filtering** — Filter by document type, practice area, or deal/matter name
- **Source attribution** — Every answer includes citations with relevance scores

## Sample Data

The repo includes synthetic sample documents in `data/sample/` so you can test immediately:
- Indemnity cap standards memo
- Deal summary (TechFlow Solutions)
- NDA negotiation playbook
- AI usage policy
- Contract review process FAQ

---

## For Developers

### Project Structure

```
legal-knowledge-base/
  lkb_app/                  # FastAPI backend
    main.py                 # App entry point and routes
    config.py               # Settings (pydantic-settings)
    models.py               # SQLAlchemy models
    schemas.py              # Pydantic request/response models
    database.py             # DB engine and session
    dependencies.py         # FastAPI dependency injection
    routers/                # API route handlers
    ingestion/              # Document parsing and chunking
    retrieval/              # Embeddings and vector search
    synthesis/              # RAG answer generation
    tagging/                # Smart metadata tagging
  lkb_frontend/             # Streamlit frontend
    app.py                  # Main app
    pages/                  # Multi-page navigation
    api_client.py           # Backend API wrapper
  data/sample/              # Synthetic example documents
  tests/                    # pytest test suite
```

### API Documentation

With the server running, visit http://localhost:8000/docs for interactive Swagger documentation.

Key endpoints:
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload a document, get tag suggestions |
| POST | `/api/v1/documents/{id}/confirm` | Confirm tags, trigger processing |
| GET | `/api/v1/documents` | List documents (with filters) |
| DELETE | `/api/v1/documents/{id}` | Delete a document |
| POST | `/api/v1/search` | Semantic search |
| POST | `/api/v1/ask` | Ask a question (RAG) |

### Tech Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2
- **Vector Store:** ChromaDB (persistent, on-disk)
- **Embeddings:** sentence-transformers (local, swappable to Voyage AI)
- **LLM:** Anthropic Claude (answer synthesis + tag suggestions + semantic chunking)
- **Frontend:** Streamlit
- **Deployment:** Docker, Railway

### Running Tests

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT License - Copyright (c) 2026 Noam Raz and Pleasant Secret Labs
