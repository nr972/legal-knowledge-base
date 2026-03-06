"""Document parsers for PDF, DOCX, TXT, and Markdown files."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import docx
import fitz  # PyMuPDF
import markdown


@dataclass
class ParsedSection:
    content: str
    heading: str | None = None
    heading_level: int | None = None
    page_number: int | None = None
    metadata: dict = field(default_factory=dict)


@dataclass
class ParsedDocument:
    sections: list[ParsedSection]
    raw_text: str
    metadata: dict = field(default_factory=dict)

    @property
    def has_structure(self) -> bool:
        """Whether the document has meaningful structural markers."""
        return any(s.heading is not None for s in self.sections)


def parse_file(file_path: Path) -> ParsedDocument:
    """Parse a file based on its extension."""
    suffix = file_path.suffix.lower()
    parsers = {
        ".pdf": parse_pdf,
        ".docx": parse_docx,
        ".txt": parse_txt,
        ".md": parse_markdown,
    }
    parser = parsers.get(suffix)
    if parser is None:
        raise ValueError(f"Unsupported file type: {suffix}")
    return parser(file_path)


def parse_pdf(file_path: Path) -> ParsedDocument:
    """Parse a PDF file, detecting headings by font size changes."""
    doc = fitz.open(file_path)
    sections: list[ParsedSection] = []
    raw_parts: list[str] = []
    current_text: list[str] = []
    current_heading: str | None = None
    current_heading_level: int | None = None
    current_page: int | None = None

    # Collect all font sizes to determine what counts as a heading
    all_font_sizes: list[float] = []
    for page in doc:
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    text = span["text"].strip()
                    if text:
                        all_font_sizes.append(span["size"])

    if not all_font_sizes:
        doc.close()
        return ParsedDocument(sections=[], raw_text="", metadata={"page_count": len(doc)})

    median_size = sorted(all_font_sizes)[len(all_font_sizes) // 2]
    heading_threshold = median_size * 1.15  # 15% larger than median = heading

    def _flush_section() -> None:
        text = "\n".join(current_text).strip()
        if text:
            sections.append(ParsedSection(
                content=text,
                heading=current_heading,
                heading_level=current_heading_level,
                page_number=current_page,
            ))
            raw_parts.append(text)

    for page_num, page in enumerate(doc, start=1):
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                line_text = ""
                is_heading = False
                for span in line["spans"]:
                    text = span["text"].strip()
                    if not text:
                        continue
                    line_text += text + " "
                    if span["size"] >= heading_threshold or span["flags"] & 2 ** 4:  # bold
                        is_heading = True

                line_text = line_text.strip()
                if not line_text:
                    continue

                if is_heading and len(line_text) < 200:
                    _flush_section()
                    current_heading = line_text
                    current_heading_level = 1 if all_font_sizes and max(all_font_sizes) - line_text.__len__() > 0 else 2  # rough estimate
                    current_page = page_num
                    current_text = []
                else:
                    if current_page is None:
                        current_page = page_num
                    current_text.append(line_text)

    _flush_section()
    doc.close()

    return ParsedDocument(
        sections=sections,
        raw_text="\n\n".join(raw_parts),
        metadata={"page_count": page_num if doc.page_count > 0 else 0},
    )


def parse_docx(file_path: Path) -> ParsedDocument:
    """Parse a DOCX file, using Word heading styles for structure."""
    document = docx.Document(file_path)
    sections: list[ParsedSection] = []
    raw_parts: list[str] = []
    current_text: list[str] = []
    current_heading: str | None = None
    current_heading_level: int | None = None

    def _flush_section() -> None:
        text = "\n".join(current_text).strip()
        if text:
            sections.append(ParsedSection(
                content=text,
                heading=current_heading,
                heading_level=current_heading_level,
            ))
            raw_parts.append(text)

    for para in document.paragraphs:
        style_name = para.style.name if para.style else ""
        text = para.text.strip()
        if not text:
            continue

        if style_name.startswith("Heading"):
            _flush_section()
            current_heading = text
            # Extract level from style name (e.g., "Heading 1" -> 1)
            level_match = re.search(r"\d+", style_name)
            current_heading_level = int(level_match.group()) if level_match else 1
            current_text = []
        else:
            current_text.append(text)

    _flush_section()

    metadata: dict = {}
    core = document.core_properties
    if core.title:
        metadata["title"] = core.title
    if core.author:
        metadata["author"] = core.author

    return ParsedDocument(
        sections=sections,
        raw_text="\n\n".join(raw_parts),
        metadata=metadata,
    )


_HEADING_PATTERN = re.compile(
    r"^(?:"
    r"(?P<md>#{1,6})\s+.+"  # Markdown headers
    r"|(?P<num>\d+(?:\.\d+)*)\s+[A-Z].+"  # Numbered sections like "1.1 Introduction"
    r"|(?:Section|Article|SECTION|ARTICLE)\s+\d+.+"  # Legal section headers
    r")$",
    re.MULTILINE,
)


def parse_txt(file_path: Path) -> ParsedDocument:
    """Parse a plain text file, detecting headings by pattern matching."""
    text = file_path.read_text(encoding="utf-8", errors="replace")
    return _parse_plain_text(text)


def parse_markdown(file_path: Path) -> ParsedDocument:
    """Parse a Markdown file using heading markers."""
    text = file_path.read_text(encoding="utf-8", errors="replace")
    parsed = _parse_plain_text(text)
    # Add rendered HTML as metadata for reference
    html = markdown.markdown(text)
    parsed.metadata["html"] = html
    return parsed


def _parse_plain_text(text: str) -> ParsedDocument:
    """Parse plain text or Markdown, detecting headings by patterns."""
    sections: list[ParsedSection] = []
    raw_parts: list[str] = []

    # Find all heading positions
    headings: list[tuple[int, int, str, int]] = []  # (start, end, heading_text, level)
    for match in _HEADING_PATTERN.finditer(text):
        heading_text = match.group().strip()
        if match.group("md"):
            level = len(match.group("md"))
            heading_text = heading_text.lstrip("#").strip()
        elif match.group("num"):
            level = match.group("num").count(".") + 1
        else:
            level = 1
        headings.append((match.start(), match.end(), heading_text, level))

    if not headings:
        # No structure detected — single section
        stripped = text.strip()
        if stripped:
            sections.append(ParsedSection(content=stripped))
            raw_parts.append(stripped)
        return ParsedDocument(sections=sections, raw_text=text.strip())

    # Text before first heading
    pre_text = text[: headings[0][0]].strip()
    if pre_text:
        sections.append(ParsedSection(content=pre_text))
        raw_parts.append(pre_text)

    # Process each heading and its content
    for i, (start, end, heading_text, level) in enumerate(headings):
        next_start = headings[i + 1][0] if i + 1 < len(headings) else len(text)
        content = text[end:next_start].strip()
        if content:
            sections.append(ParsedSection(
                content=content,
                heading=heading_text,
                heading_level=level,
            ))
            raw_parts.append(content)

    return ParsedDocument(
        sections=sections,
        raw_text="\n\n".join(raw_parts),
    )
