from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Image,
    Flowable,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen.canvas import Canvas


# -----------------------------
# Utilities
# -----------------------------

def _safe(text: str) -> str:
    """Escape XML entities and convert newlines to <br/>."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return escape(text).replace("\n", "<br/>")


def _normalize_lines(text: str) -> List[str]:
    """Split into non-empty logical lines."""
    if not text:
        return []
    return [ln.rstrip() for ln in text.splitlines() if ln.strip()]


def _is_bullet_line(line: str) -> bool:
    s = line.lstrip()
    return s.startswith("- ") or s.startswith("* ") or s.startswith("• ")


def _split_bullet_blocks(lines: Sequence[str]) -> List[Tuple[str, List[str]]]:
    """
    Group lines into blocks: ("bullets" or "para", block_lines).
    Allows mixing bullets and paragraphs.
    """
    blocks: List[Tuple[str, List[str]]] = []
    cur_kind: Optional[str] = None
    cur: List[str] = []

    def flush():
        nonlocal cur, cur_kind, blocks
        if cur:
            blocks.append((cur_kind or "para", cur))
        cur, cur_kind = [], None

    for ln in lines:
        kind = "bullets" if _is_bullet_line(ln) else "para"
        if cur_kind is None:
            cur_kind = kind
        if kind != cur_kind:
            flush()
            cur_kind = kind
        cur.append(ln)
    flush()
    return blocks


def _maybe_parse_markdown_table(lines: Sequence[str]) -> Optional[Table]:
    """
    Detect & parse a basic Markdown pipe-table:
      Header:  "A | B | C"
      Divider: "---|----|---"  (colons for align are ignored)
      Rows:    "v1 | v2 | v3"
    Returns a reportlab Table if detected; else None.
    """
    if len(lines) < 2:
        return None

    # Find contiguous pipe-table region starting with header + divider
    header_idx = None
    for i in range(len(lines) - 1):
        if "|" in lines[i] and re.search(r"^\s*:?-{3,}\s*(\|\s*:?-{3,}\s*)+$", lines[i + 1].strip()):
            header_idx = i
            break
    if header_idx is None:
        return None

    # Collect table lines until a non-pipe row or blank line
    tbl_lines: List[str] = []
    i = header_idx
    while i < len(lines) and "|" in lines[i]:
        tbl_lines.append(lines[i])
        i += 1

    if len(tbl_lines) < 2:
        return None

    # Build data rows (skip divider row)
    def split_row(row: str) -> List[str]:
        # Split, strip cells, drop leading/trailing empty due to edge pipes
        cells = [c.strip() for c in row.split("|")]
        # trim empties at ends
        if cells and cells[0] == "":
            cells = cells[1:]
        if cells and cells[-1] == "":
            cells = cells[:-1]
        return [escape(c) for c in cells]

    header = split_row(tbl_lines[0])
    divider = tbl_lines[1]
    if not re.search(r"-{3,}", divider):
        return None

    data = [header]
    for row in tbl_lines[2:]:
        if "|" not in row:
            break
        data.append(split_row(row))

    # Build Table
    t = Table(data, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            ]
        )
    )
    return t


def _render_text_block(story: List[Flowable], text: str, styles) -> None:
    """
    Render a text block with auto bullet and markdown table support.
    - Handles bullets for lines starting with -, *, •
    - Renders a markdown pipe-table if present
    - Falls back to paragraph(s)
    """
    if not text:
        return

    lines = _normalize_lines(text)

    # Try a markdown table if present
    tbl = _maybe_parse_markdown_table(lines)
    if tbl is not None:
        story.append(tbl)
        return

    # Otherwise, split into bullet/para blocks and render
    for kind, block_lines in _split_bullet_blocks(lines):
        if kind == "bullets":
            for ln in block_lines:
                # remove bullet marker
                s = ln.lstrip()
                s = s[2:].strip() if s and s[0] in "-*•" else s
                story.append(Paragraph(f"• {_safe(s)}", styles["Bullet1"]))
        else:
            story.append(Paragraph(_safe("\n".join(block_lines)), styles["BodyText"]))


def _add_page_number(canvas: Canvas, doc):
    """Footer page number."""
    canvas.saveState()
    canvas.setFont("Helvetica", 9)
    canvas.drawCentredString(A4[0] / 2.0, 0.5 * inch, str(canvas.getPageNumber()))
    canvas.restoreState()


# -----------------------------
# TOC-enabled DocTemplate
# -----------------------------

class TOCDoc(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        # Capture our heading paragraphs for the TOC
        if hasattr(flowable, "toc_level"):
            level = int(getattr(flowable, "toc_level", 0))
            try:
                text = flowable.getPlainText()
            except Exception:
                text = ""
            self.notify("TOCEntry", (level, text, self.page))


def _add_heading(story: List[Flowable], text: str, styles, level: int = 1) -> None:
    """Add a heading and tag it for TOC capture."""
    style = styles["H1"] if level == 1 else styles["H2"]
    p = Paragraph(escape(text), style)
    setattr(p, "toc_level", 0 if level == 1 else 1)
    story.append(p)


# -----------------------------
# Public API
# -----------------------------

def generate_pdf_from_sections(sections: Dict[str, Any], output_path: str) -> str:
    """
    Build a white paper PDF from a `sections` dict in this canonical order:

    Cover Page (dict):
      title, subtitle, author, date, logo_path (optional)

    Executive Summary (str)

    Table of Contents (auto)

    1. Introduction (str)

    2. Session Insights / Findings / Analysis:
      - Either a single string, OR a list of sessions:
        [
          {
            "title": str,
            "details": str,
            "head_and_speaker": str,
            "key_points": List[str],
            "discussions": List[str],
            "summary": str,
          },
          ...
        ]

    3. Recommendations (str | List[str])

    4. Conclusion (str)

    5. Annexes (str | List[str])

    6. References (str | List[str])
    """
    doc = TOCDoc(
        output_path,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72,
    )

    # Styles
    styles = getSampleStyleSheet()
    styles["BodyText"].fontSize = 11
    styles["Normal"].fontSize = 11

    # Custom heading styles (don’t override built-ins)
    styles.add(ParagraphStyle(name="H1", parent=styles["Heading1"], spaceAfter=12))
    styles.add(ParagraphStyle(name="H2", parent=styles["Heading2"], spaceAfter=8))
    styles.add(ParagraphStyle(name="Bullet1", parent=styles["Normal"], leftIndent=18, bulletIndent=9, spaceAfter=4))

    # Table of Contents component
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(name="TOCLevel1", parent=styles["Normal"], leftIndent=0, firstLineIndent=-10, spaceBefore=2, fontSize=11),
        ParagraphStyle(name="TOCLevel2", parent=styles["Normal"], leftIndent=14, firstLineIndent=-10, spaceBefore=1, fontSize=10),
    ]

    story: List[Flowable] = []

    # ---- Cover Page (no TOC entry)
    cover = sections.get("Cover Page", {}) or {}
    story.append(Spacer(1, 2 * inch))
    story.append(Paragraph(f"<para align='center'><b>{escape(cover.get('title') or 'White Paper')}</b></para>", styles["Title"]))

    if cover.get("subtitle"):
        story.append(Spacer(1, 0.25 * inch))
        story.append(Paragraph(f"<para align='center'>{escape(cover['subtitle'])}</para>", styles["Normal"]))

    if cover.get("author"):
        story.append(Spacer(1, 0.35 * inch))
        story.append(Paragraph(f"<para align='center'><b>{escape(cover['author'])}</b></para>", styles["Normal"]))

    if cover.get("date"):
        story.append(Paragraph(f"<para align='center'>{escape(cover['date'])}</para>", styles["Normal"]))

    logo_path = cover.get("logo_path")
    if logo_path and os.path.exists(logo_path):
        story.append(Spacer(1, 0.35 * inch))
        img = Image(logo_path, width=2.2 * inch, height=2.2 * inch)
        img.hAlign = "CENTER"
        story.append(img)

    story.append(PageBreak())

    # ---- Executive Summary
    exec_sum = sections.get("Executive Summary")
    if exec_sum:
        _add_heading(story, "Executive Summary", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        _render_text_block(story, str(exec_sum), styles)
        story.append(PageBreak())

    # ---- Table of Contents (auto)
    _add_heading(story, "Table of Contents", styles, level=1)
    story.append(Spacer(1, 0.1 * inch))
    story.append(toc)
    story.append(PageBreak())

    # ---- 1. Introduction
    intro = sections.get("Introduction")
    if intro:
        _add_heading(story, "1. Introduction", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        _render_text_block(story, str(intro), styles)
        story.append(PageBreak())

    # ---- 2. Session Insights / Findings / Analysis
    sess = sections.get("Session Insights")
    if sess:
        _add_heading(story, "2. Session Insights / Findings / Analysis", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        if isinstance(sess, str):
            _render_text_block(story, sess, styles)
        else:
            # Assume list of session dicts
            for idx, s in enumerate(sess, start=1):
                title = s.get("title") or f"Session {idx}"
                _add_heading(story, f"2.{idx} {title}", styles, level=2)

                if s.get("details"):
                    story.append(Paragraph("<i>Detailed presentation of key points discussed</i>", styles["BodyText"]))
                    story.append(Spacer(1, 0.05 * inch))
                    _render_text_block(story, s["details"], styles)

                if s.get("head_and_speaker"):
                    story.append(Spacer(1, 0.08 * inch))
                    story.append(Paragraph("<i>Head and Speaker contributions or expert commentary</i>", styles["BodyText"]))
                    story.append(Spacer(1, 0.05 * inch))
                    _render_text_block(story, s["head_and_speaker"], styles)

                if s.get("key_points"):
                    story.append(Spacer(1, 0.08 * inch))
                    story.append(Paragraph("<b>Key Points</b>", styles["BodyText"]))
                    for point in s["key_points"]:
                        story.append(Paragraph(f"• {escape(str(point))}", styles["Bullet1"]))

                if s.get("discussions"):
                    story.append(Spacer(1, 0.08 * inch))
                    story.append(Paragraph("<b>Discussions</b>", styles["BodyText"]))
                    for d in s["discussions"]:
                        story.append(Paragraph(f"• {escape(str(d))}", styles["Bullet1"]))

                if s.get("summary"):
                    story.append(Spacer(1, 0.08 * inch))
                    story.append(Paragraph("<b>Summary</b>", styles["BodyText"]))
                    _render_text_block(story, s["summary"], styles)

                story.append(Spacer(1, 0.15 * inch))
        story.append(PageBreak())

    # ---- 3. Recommendations
    recs = sections.get("Recommendations")
    if recs:
        _add_heading(story, "3. Recommendations", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        if isinstance(recs, (list, tuple)):
            story.append(Paragraph("<i>Targeted, actionable recommendations</i>", styles["BodyText"]))
            for r in recs:
                story.append(Paragraph(f"• {escape(str(r))}", styles["Bullet1"]))
        else:
            _render_text_block(story, str(recs), styles)
        story.append(PageBreak())

    # ---- 4. Conclusion
    concl = sections.get("Conclusion")
    if concl:
        _add_heading(story, "4. Conclusion", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        _render_text_block(story, str(concl), styles)
        story.append(PageBreak())

    # ---- 5. Annexes (if needed)
    annex = sections.get("Annexes")
    if annex:
        _add_heading(story, "5. Annexes (if needed)", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        if isinstance(annex, (list, tuple)):
            for a in annex:
                story.append(Paragraph(f"• {escape(str(a))}", styles["Bullet1"]))
        else:
            _render_text_block(story, str(annex), styles)
        story.append(PageBreak())

    # ---- 6. References (if needed)
    refs = sections.get("References")
    if refs:
        _add_heading(story, "6. References (if needed)", styles, level=1)
        story.append(Spacer(1, 0.1 * inch))
        if isinstance(refs, (list, tuple)):
            for i, ref in enumerate(refs, start=1):
                story.append(Paragraph(f"{i}. {escape(str(ref))}", styles["BodyText"]))
        else:
            _render_text_block(story, str(refs), styles)

    # ---- Build with page numbers and TOC resolution (multi-pass)
    try:
        doc.multiBuild(
            story,
            onFirstPage=_add_page_number,     # keep page number on cover; remove if undesired
            onLaterPages=_add_page_number,
        )
    except AttributeError:
        # Older reportlab fallback
        doc.build(
            story,
            onFirstPage=_add_page_number,
            onLaterPages=_add_page_number,
        )

    return output_path
