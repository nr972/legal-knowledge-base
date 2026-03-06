"""3-tier hybrid document chunking engine.

Tier 1: Structure-based — uses document headings/sections
Tier 2: Claude-based — asks Claude to identify logical boundaries
Tier 3: Embedding-based — detects topic shifts via embedding similarity
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import anthropic
import numpy as np

from lkb_app.config import settings
from lkb_app.ingestion.parsers import ParsedDocument, ParsedSection

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    content: str
    chunk_index: int
    metadata: dict = field(default_factory=dict)
    chunking_tier: str = ""  # "structure", "claude", "embedding"


def chunk_document(
    parsed: ParsedDocument,
    embedding_fn: callable | None = None,
    max_chunk_size: int | None = None,
    overlap: int | None = None,
    claude_threshold: int | None = None,
) -> list[Chunk]:
    """Chunk a parsed document using the 3-tier hybrid strategy.

    Args:
        parsed: The parsed document with sections.
        embedding_fn: Function that takes list[str] and returns list of embedding vectors.
            Required for Tier 3 fallback.
        max_chunk_size: Maximum chunk size in characters.
        overlap: Overlap between adjacent chunks in characters.
        claude_threshold: Max text size (chars) for Claude-based chunking.
    """
    max_size = max_chunk_size or settings.chunk_max_size
    ovlp = overlap or settings.chunk_overlap
    threshold = claude_threshold or settings.claude_chunking_threshold

    if parsed.has_structure:
        # Tier 1: Structure-based chunking
        chunks = _tier1_structure(parsed.sections, max_size, ovlp, embedding_fn, threshold)
    else:
        # No structure — use Tier 2 or 3 on the full text
        raw = parsed.raw_text
        if len(raw) < threshold and settings.anthropic_api_key:
            chunks = _tier2_claude(raw, max_size, ovlp)
        elif embedding_fn is not None:
            chunks = _tier3_embedding(raw, embedding_fn, max_size, ovlp)
        else:
            # Final fallback: simple recursive character splitting
            chunks = _fallback_split(raw, max_size, ovlp)

    # Assign chunk indices
    for i, chunk in enumerate(chunks):
        chunk.chunk_index = i

    return chunks


def _tier1_structure(
    sections: list[ParsedSection],
    max_size: int,
    overlap: int,
    embedding_fn: callable | None,
    claude_threshold: int,
) -> list[Chunk]:
    """Tier 1: Split on document structure, subdivide large sections."""
    chunks: list[Chunk] = []

    for section in sections:
        metadata = {}
        if section.heading:
            metadata["heading"] = section.heading
            metadata["heading_level"] = section.heading_level
        if section.page_number:
            metadata["page_number"] = section.page_number

        if len(section.content) <= max_size:
            content = section.content
            if section.heading:
                content = f"{section.heading}\n\n{content}"
            chunks.append(Chunk(
                content=content,
                chunk_index=0,
                metadata=metadata,
                chunking_tier="structure",
            ))
        else:
            # Section too large — subdivide with Tier 2 or 3
            text = section.content
            if section.heading:
                text = f"{section.heading}\n\n{text}"

            if len(text) < claude_threshold and settings.anthropic_api_key:
                sub_chunks = _tier2_claude(text, max_size, overlap)
            elif embedding_fn is not None:
                sub_chunks = _tier3_embedding(text, embedding_fn, max_size, overlap)
            else:
                sub_chunks = _fallback_split(text, max_size, overlap)

            for sc in sub_chunks:
                sc.metadata.update(metadata)
            chunks.extend(sub_chunks)

    return chunks


def _tier2_claude(text: str, max_size: int, overlap: int) -> list[Chunk]:
    """Tier 2: Use Claude to identify logical section boundaries."""
    try:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

        # Ask Claude to find boundary positions
        prompt = f"""Analyze this legal text and identify the logical topic boundaries where the subject matter changes. Return ONLY a JSON array of character positions (integers) where boundaries should be placed.

For example, if the text has 3 logical sections, return 2 boundary positions: [450, 1230]

If the text is a single coherent topic, return an empty array: []

Consider boundaries at:
- Topic changes
- New legal issues or clauses
- Transitions between analysis sections
- Changes in subject matter

Text to analyze (first {min(len(text), 8000)} characters):
\"\"\"
{text[:8000]}
\"\"\"

Return ONLY the JSON array of integer positions, nothing else."""

        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = response.content[0].text.strip()
        # Extract JSON array from response
        import json
        # Handle cases where Claude wraps in markdown
        if "```" in response_text:
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
            response_text = response_text.strip()

        boundaries = json.loads(response_text)

        if not boundaries or not isinstance(boundaries, list):
            return _fallback_split(text, max_size, overlap)

        # Validate and sort boundaries
        boundaries = sorted(int(b) for b in boundaries if 0 < int(b) < len(text))

        # Split text at boundaries
        chunks: list[Chunk] = []
        positions = [0] + boundaries + [len(text)]

        for i in range(len(positions) - 1):
            start = max(0, positions[i] - overlap) if i > 0 else 0
            end = positions[i + 1]
            segment = text[start:end].strip()

            if not segment:
                continue

            if len(segment) > max_size:
                # Still too large — fall back to simple splitting
                sub_chunks = _fallback_split(segment, max_size, overlap)
                for sc in sub_chunks:
                    sc.chunking_tier = "claude"
                chunks.extend(sub_chunks)
            else:
                chunks.append(Chunk(content=segment, chunk_index=0, chunking_tier="claude"))

        return chunks if chunks else _fallback_split(text, max_size, overlap)

    except Exception:
        logger.warning("Claude chunking failed, falling back to simple splitting", exc_info=True)
        return _fallback_split(text, max_size, overlap)


def _tier3_embedding(
    text: str,
    embedding_fn: callable,
    max_size: int,
    overlap: int,
    window_size: int = 300,
    similarity_threshold: float = 0.5,
) -> list[Chunk]:
    """Tier 3: Detect topic boundaries using embedding similarity."""
    try:
        # Split text into sliding windows
        sentences = _split_into_sentences(text)
        if len(sentences) <= 1:
            return [Chunk(content=text.strip(), chunk_index=0, chunking_tier="embedding")]

        # Group sentences into windows
        windows: list[str] = []
        window_starts: list[int] = []
        current_pos = 0

        current_window: list[str] = []
        current_len = 0
        for sentence in sentences:
            current_window.append(sentence)
            current_len += len(sentence)
            if current_len >= window_size:
                window_text = " ".join(current_window)
                windows.append(window_text)
                window_starts.append(current_pos)
                current_pos += len(window_text)
                current_window = []
                current_len = 0

        if current_window:
            window_text = " ".join(current_window)
            windows.append(window_text)
            window_starts.append(current_pos)

        if len(windows) <= 1:
            return [Chunk(content=text.strip(), chunk_index=0, chunking_tier="embedding")]

        # Get embeddings for all windows
        embeddings = embedding_fn(windows)

        # Find boundaries where similarity drops
        boundaries: list[int] = []
        for i in range(1, len(embeddings)):
            vec_a = np.array(embeddings[i - 1])
            vec_b = np.array(embeddings[i])
            similarity = np.dot(vec_a, vec_b) / (np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
            if similarity < similarity_threshold:
                # Find the character position between these windows
                boundary_pos = window_starts[i] if i < len(window_starts) else len(text)
                boundaries.append(boundary_pos)

        if not boundaries:
            return _fallback_split(text, max_size, overlap)

        # Split at boundaries
        chunks: list[Chunk] = []
        positions = [0] + boundaries + [len(text)]
        for i in range(len(positions) - 1):
            start = max(0, positions[i] - overlap) if i > 0 else 0
            end = positions[i + 1]
            segment = text[start:end].strip()
            if not segment:
                continue
            if len(segment) > max_size:
                sub_chunks = _fallback_split(segment, max_size, overlap)
                for sc in sub_chunks:
                    sc.chunking_tier = "embedding"
                chunks.extend(sub_chunks)
            else:
                chunks.append(Chunk(content=segment, chunk_index=0, chunking_tier="embedding"))

        return chunks if chunks else _fallback_split(text, max_size, overlap)

    except Exception:
        logger.warning("Embedding chunking failed, falling back to simple splitting", exc_info=True)
        return _fallback_split(text, max_size, overlap)


def _fallback_split(text: str, max_size: int, overlap: int) -> list[Chunk]:
    """Simple recursive character splitting as final fallback."""
    chunks: list[Chunk] = []
    # Try splitting on paragraph breaks first, then sentences, then characters
    separators = ["\n\n", "\n", ". ", " "]

    segments = _recursive_split(text, separators, max_size)

    for i, segment in enumerate(segments):
        content = segment.strip()
        if not content:
            continue

        # Add overlap from previous segment
        if i > 0 and overlap > 0:
            prev = segments[i - 1]
            overlap_text = prev[-overlap:] if len(prev) > overlap else prev
            # Only prepend if it doesn't make the chunk too large
            if len(overlap_text) + len(content) <= max_size:
                content = overlap_text.strip() + " " + content

        chunks.append(Chunk(content=content, chunk_index=0, chunking_tier="fallback"))

    return chunks


def _recursive_split(text: str, separators: list[str], max_size: int) -> list[str]:
    """Recursively split text using a hierarchy of separators."""
    if len(text) <= max_size:
        return [text]

    if not separators:
        # Last resort: hard split at max_size
        return [text[i : i + max_size] for i in range(0, len(text), max_size)]

    sep = separators[0]
    parts = text.split(sep)

    segments: list[str] = []
    current = ""

    for part in parts:
        candidate = current + sep + part if current else part
        if len(candidate) <= max_size:
            current = candidate
        else:
            if current:
                segments.append(current)
            if len(part) > max_size:
                # This part alone is too large — split with next separator
                segments.extend(_recursive_split(part, separators[1:], max_size))
                current = ""
            else:
                current = part

    if current:
        segments.append(current)

    return segments


def _split_into_sentences(text: str) -> list[str]:
    """Split text into sentences using simple heuristics."""
    import re
    # Split on sentence-ending punctuation followed by space or newline
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if s.strip()]
