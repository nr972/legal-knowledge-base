"""API client for communicating with the FastAPI backend."""

from __future__ import annotations

import os

import requests

API_BASE = os.environ.get("LKB_API_URL", "http://localhost:8000")


def health_check() -> dict:
    resp = requests.get(f"{API_BASE}/api/v1/health", timeout=5)
    resp.raise_for_status()
    return resp.json()


def upload_document(file_bytes: bytes, filename: str) -> dict:
    resp = requests.post(
        f"{API_BASE}/api/v1/documents/upload",
        files={"file": (filename, file_bytes)},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def confirm_document(document_id: int, metadata: dict) -> dict:
    resp = requests.post(
        f"{API_BASE}/api/v1/documents/{document_id}/confirm",
        json=metadata,
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def list_documents(
    document_type: str | None = None,
    practice_area: str | None = None,
    status: str | None = None,
) -> dict:
    params = {}
    if document_type:
        params["document_type"] = document_type
    if practice_area:
        params["practice_area"] = practice_area
    if status:
        params["status"] = status
    resp = requests.get(f"{API_BASE}/api/v1/documents", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_document(document_id: int) -> dict:
    resp = requests.get(f"{API_BASE}/api/v1/documents/{document_id}", timeout=30)
    resp.raise_for_status()
    return resp.json()


def delete_document(document_id: int) -> dict:
    resp = requests.delete(f"{API_BASE}/api/v1/documents/{document_id}", timeout=30)
    resp.raise_for_status()
    return resp.json()


def search(query: str, top_k: int = 10, **filters) -> dict:
    payload = {"query": query, "top_k": top_k}
    payload.update({k: v for k, v in filters.items() if v is not None})
    resp = requests.post(f"{API_BASE}/api/v1/search", json=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()


def ask_question(question: str, top_k: int = 10, **filters) -> dict:
    payload = {"question": question, "top_k": top_k}
    payload.update({k: v for k, v in filters.items() if v is not None})
    resp = requests.post(f"{API_BASE}/api/v1/ask", json=payload, timeout=120)
    resp.raise_for_status()
    return resp.json()


def get_tag_options() -> dict:
    resp = requests.get(f"{API_BASE}/api/v1/tags/suggestions", timeout=10)
    resp.raise_for_status()
    return resp.json()


def shutdown() -> dict:
    resp = requests.post(f"{API_BASE}/api/v1/shutdown", timeout=5)
    resp.raise_for_status()
    return resp.json()
