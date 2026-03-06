"""Frequency-based refinement of tag suggestions from historical patterns."""

from __future__ import annotations

import logging
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from lkb_app.models import TagSuggestionHistory
from lkb_app.schemas import TagSuggestion

logger = logging.getLogger(__name__)


def refine_suggestion(
    db: Session,
    claude_suggestion: TagSuggestion,
    min_history: int = 5,
) -> TagSuggestion:
    """Refine Claude's suggestion using historical user acceptance patterns.

    If users frequently override Claude's suggestions for similar documents,
    adjust the suggestion based on what users actually select.

    Args:
        db: Database session.
        claude_suggestion: The initial suggestion from Claude.
        min_history: Minimum number of historical records needed before
            overriding Claude's suggestion.
    """
    history = db.execute(
        select(TagSuggestionHistory).order_by(
            TagSuggestionHistory.created_at.desc()
        ).limit(100)
    ).scalars().all()

    if len(history) < min_history:
        return claude_suggestion

    refined = TagSuggestion(
        document_type=claude_suggestion.document_type,
        practice_area=claude_suggestion.practice_area,
        tags=list(claude_suggestion.tags),
        deal_matter_name=claude_suggestion.deal_matter_name,
        confidence=claude_suggestion.confidence,
    )

    # Check if Claude's document_type suggestion is frequently overridden
    doc_type_str = claude_suggestion.document_type.value
    override_records = [
        h for h in history if h.document_type_suggested == doc_type_str
    ]

    if len(override_records) >= min_history:
        accepted_types = Counter(h.document_type_accepted for h in override_records)
        most_common_accepted = accepted_types.most_common(1)[0]
        # If users override >60% of the time, use the user-preferred type
        override_rate = most_common_accepted[1] / len(override_records)
        if most_common_accepted[0] != doc_type_str and override_rate > 0.6:
            from lkb_app.tagging.suggester import _safe_enum
            from lkb_app.models import DocumentType
            refined.document_type = _safe_enum(
                DocumentType, most_common_accepted[0], refined.document_type
            )
            logger.info(
                "Overriding doc_type from %s to %s (%.0f%% override rate)",
                doc_type_str, most_common_accepted[0], override_rate * 100,
            )

    # Check practice area override patterns
    pa_str = claude_suggestion.practice_area.value
    pa_records = [h for h in history if h.practice_area_suggested == pa_str]

    if len(pa_records) >= min_history:
        accepted_pas = Counter(h.practice_area_accepted for h in pa_records)
        most_common_pa = accepted_pas.most_common(1)[0]
        override_rate = most_common_pa[1] / len(pa_records)
        if most_common_pa[0] != pa_str and override_rate > 0.6:
            from lkb_app.tagging.suggester import _safe_enum
            from lkb_app.models import PracticeArea
            refined.practice_area = _safe_enum(
                PracticeArea, most_common_pa[0], refined.practice_area
            )

    # Augment tags with frequently co-occurring tags from history
    all_accepted_tags: list[str] = []
    for h in history:
        if h.tags_accepted:
            all_accepted_tags.extend(h.tags_accepted)

    if all_accepted_tags:
        tag_counts = Counter(all_accepted_tags)
        # Add popular tags that aren't already in the suggestion
        popular = [
            tag for tag, count in tag_counts.most_common(5)
            if tag not in refined.tags and count >= 3
        ]
        refined.tags = refined.tags + popular[:3]  # Add up to 3 popular tags

    return refined


def record_tag_decision(
    db: Session,
    document_id: int,
    suggested: TagSuggestion,
    accepted_document_type: str,
    accepted_practice_area: str,
    accepted_tags: list[str],
    accepted_deal_matter_name: str | None,
    content_preview: str,
) -> None:
    """Record a tag suggestion and the user's actual choice for learning."""
    record = TagSuggestionHistory(
        document_id=document_id,
        document_type_suggested=suggested.document_type.value,
        document_type_accepted=accepted_document_type,
        practice_area_suggested=suggested.practice_area.value,
        practice_area_accepted=accepted_practice_area,
        tags_suggested=list(suggested.tags),
        tags_accepted=accepted_tags,
        deal_matter_name_suggested=suggested.deal_matter_name,
        deal_matter_name_accepted=accepted_deal_matter_name,
        document_content_preview=content_preview[:500] if content_preview else None,
    )
    db.add(record)
    db.commit()
