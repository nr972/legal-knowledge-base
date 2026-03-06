"""Claude-based document tag suggestion."""

from __future__ import annotations

import json
import logging

import anthropic

from lkb_app.config import settings
from lkb_app.models import DocumentType, PracticeArea
from lkb_app.schemas import TagSuggestion

logger = logging.getLogger(__name__)

_SUGGESTION_PROMPT = """You are a legal document classifier. Analyze the document filename and content preview below, then suggest metadata tags.

Filename: {filename}

Content preview:
\"\"\"
{content_preview}
\"\"\"

Classify this document and return a JSON object with these fields:
- "document_type": one of {doc_types}
- "practice_area": one of {practice_areas}
- "tags": list of 2-5 relevant keyword tags (lowercase, e.g. ["indemnity", "liability cap", "saas"])
- "deal_matter_name": the deal or matter name if identifiable from the content, or null
- "confidence": a float 0.0-1.0 indicating your confidence in the classification

Return ONLY the JSON object, no other text."""


def suggest_tags(filename: str, content_preview: str) -> TagSuggestion:
    """Use Claude to suggest metadata tags for a document.

    Args:
        filename: Original filename of the uploaded document.
        content_preview: First ~2000 chars of extracted text.

    Returns:
        TagSuggestion with Claude's best guesses.
    """
    if not settings.anthropic_api_key:
        return _default_suggestion()

    doc_types = [dt.value for dt in DocumentType]
    practice_areas = [pa.value for pa in PracticeArea]

    prompt = _SUGGESTION_PROMPT.format(
        filename=filename,
        content_preview=content_preview[:2000],
        doc_types=doc_types,
        practice_areas=practice_areas,
    )

    try:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = response.content[0].text.strip()

        # Handle markdown-wrapped JSON
        if "```" in response_text:
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
            response_text = response_text.strip()

        data = json.loads(response_text)

        # Validate and map to enums
        doc_type = _safe_enum(DocumentType, data.get("document_type"), DocumentType.OTHER)
        practice_area = _safe_enum(PracticeArea, data.get("practice_area"), PracticeArea.OTHER)

        return TagSuggestion(
            document_type=doc_type,
            practice_area=practice_area,
            tags=data.get("tags", [])[:10],  # Cap at 10 tags
            deal_matter_name=data.get("deal_matter_name"),
            confidence=min(1.0, max(0.0, float(data.get("confidence", 0.5)))),
        )

    except Exception:
        logger.warning("Claude tag suggestion failed, using defaults", exc_info=True)
        return _default_suggestion()


def _default_suggestion() -> TagSuggestion:
    """Return a default suggestion when Claude is unavailable."""
    return TagSuggestion(
        document_type=DocumentType.OTHER,
        practice_area=PracticeArea.OTHER,
        tags=[],
        deal_matter_name=None,
        confidence=0.0,
    )


def _safe_enum(enum_class, value, default):
    """Safely convert a string to an enum value."""
    if value is None:
        return default
    try:
        return enum_class(value)
    except ValueError:
        return default
