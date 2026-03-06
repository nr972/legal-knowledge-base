import os
import signal
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from lkb_app.config import settings
from lkb_app.database import init_db
from lkb_app.routers import documents, search
from lkb_app.schemas import HealthResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup."""
    init_db()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="Legal Knowledge Base",
    description="RAG-powered institutional memory for legal teams",
    version="0.1.0",
    lifespan=lifespan,
)


app.include_router(documents.router)
app.include_router(search.router)


@app.get("/api/v1/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse()


@app.get("/api/v1/tags/suggestions")
def get_tag_options() -> dict:
    """Return available tag categories for the frontend."""
    from lkb_app.models import DocumentType, PracticeArea
    return {
        "document_types": [dt.value for dt in DocumentType],
        "practice_areas": [pa.value for pa in PracticeArea],
    }


@app.post("/api/v1/shutdown")
def shutdown() -> dict:
    """Gracefully shut down all services.

    Sends SIGTERM to the process group after a short delay so the HTTP
    response is returned first. The startup script's trap handler takes
    care of cleaning up all child processes.
    """
    def _deferred_shutdown() -> None:
        # Send SIGTERM to the entire process group so the startup script's
        # trap fires and cleans up both API and frontend processes.
        try:
            os.killpg(os.getpgid(os.getpid()), signal.SIGTERM)
        except OSError:
            # Fallback: kill just this process (e.g. not launched via start.sh)
            os.kill(os.getpid(), signal.SIGTERM)

    threading.Timer(0.5, _deferred_shutdown).start()
    return {"detail": "Shutdown initiated"}
