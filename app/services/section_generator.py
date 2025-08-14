import os
import re
from typing import List, Dict, Any, Optional
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib import colors

from app.config import Config

# ------------------------
# Output directory setup
# ------------------------
PDF_OUTPUT_DIR = "generated_pdfs"
os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

# ------------------------
# OpenAI compatibility
# ------------------------
NEW_SDK = False
_client = None
try:
    # New OpenAI SDK (>=1.x)
    from openai import OpenAI  # type: ignore
    NEW_SDK = True
except Exception:
    import openai as openai_legacy  # type: ignore

OPENAI_MODEL = getattr(Config, "OPENAI_MODEL", None) or ("gpt-4.1-mini" if NEW_SDK else "gpt-4")

def _get_client():
    global _client
    if NEW_SDK:
        if _client is None:
            _client = OpenAI(api_key=Config.OPENAI_API_KEY)
        return _client
    else:
        openai_legacy.api_key = Config.OPENAI_API_KEY
        return openai_legacy


# ------------------------
# Text utilities & styles
# ------------------------

def normalize_bullets(text: str) -> str:
    """
    Normalize inline bullets so they start on their own lines.
    Converts "-", "•", "*" that appear mid-line into newline-prefixed bullets.
    """
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Ensure a newline before bullets not already at start-of-line
    text = re.sub(r"(?<!^)(?<!\n)[ \t]*([\-•\*])\s+", r"\n\1 ", text)
    return text


def get_styles():
    styles = getSampleStyleSheet()
    # Base paragraph style (justified)
    styles.add(ParagraphStyle(
        name="Justify", alignment=TA_JUSTIFY, fontSize=11, leading=16, spaceAfter=10
    ))
    # Headings (don’t overwrite built-ins)
    styles.add(ParagraphStyle(name="H1", fontSize=20, leading=24, spaceAfter=16, spaceBefore=10))
    styles.add(ParagraphStyle(name="H2", fontSize=16, leading=20, spaceAfter=12, spaceBefore=8))
    styles.add(ParagraphStyle(name="H3", fontSize=14, leading=18, spaceAfter=10, spaceBefore=6))
    return styles


# ------------------------
# Rendering helpers
# ------------------------

def _is_table_row(line: str) -> bool:
    """Heuristic: line looks like a markdown pipe row if it has 2+ '|' pipes."""
    if "|" not in line:
        return False
    # strip leading/trailing pipes so things like "| a | b |" and "a | b" are OK
    parts = [c.strip() for c in line.strip().strip("|").split("|")]
    return len(parts) >= 2 and all(len(p) >= 0 for p in parts)


def _render_table(table_lines: List[str], story: List, styles):
    """
    Render a simple markdown pipe-table.
    Uses first row as header; rest are body rows. Ignores explicit --- divider if present.
    """
    def split_row(row: str) -> List[str]:
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        return [escape(c) for c in cells]

    if not table_lines:
        return

    # If a divider row exists on line 2 (---|---), skip it
    header = split_row(table_lines[0])
    data_rows = table_lines[1:]
    if data_rows and re.match(r"^\s*:?-{3,}\s*(\|\s*:?-{3,}\s*)+$", data_rows[0]):
        data_rows = data_rows[1:]

    rows = [split_row(r) for r in data_rows]
    table_data = [header] + rows if rows else [header]

    tbl = Table(table_data, hAlign="LEFT")
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 12))


def _render_paragraph_or_bullets(para_block: str, story: List, styles):
    """
    Render a paragraph block that may contain:
    - H2 / H3 markdown headers
    - Bullet lines starting with "• ", "- ", or "* "
    - Plain paragraphs
    """
    # Bold syntax: **text**
    para_block = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", para_block)

    # Split into lines to detect headers & bullets
    for line in para_block.split("\n"):
        line = line.strip()
        if not line:
            continue

        # Markdown headers
        if line.startswith("### "):
            story.append(Paragraph(escape(line[4:]), styles["H3"]))
            continue
        if line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["H2"]))
            continue

        # Bullets
        if line.startswith(("• ", "- ", "* ")):
            # Normalize all to bullet symbol
            if line[0] in "-*":
                bullet_text = line[2:].strip()
            else:
                bullet_text = line[2:].strip()
            story.append(Paragraph(f"<bullet>&bull;</bullet> {escape(bullet_text)}", styles["Justify"]))
            continue

        # Plain paragraph
        story.append(Paragraph(escape(line), styles["Justify"]))
        story.append(Spacer(1, 10))


# ------------------------
# Public API
# ------------------------

def save_pdf(filename: str, section_title: str, content: str) -> str:
    """
    Save a single-section PDF with a heading and content that may include:
      - Markdown H2/H3 ("##", "###")
      - Bullets ("•", "-", "*")
      - Markdown pipe tables (first row header)
    """
    filepath = os.path.join(PDF_OUTPUT_DIR, filename)
    styles = get_styles()
    story = [Paragraph(escape(section_title), styles["H1"]), Spacer(1, 12)]

    content = normalize_bullets((content or "").strip())
    lines = content.split("\n")

    table_lines: List[str] = []
    buffer: List[str] = []

    def flush_table():
        nonlocal table_lines
        if table_lines:
            _render_table(table_lines, story, styles)
            table_lines = []

    def flush_buffer():
        nonlocal buffer
        if buffer:
            # Split paragraphs by blank line
            paragraphs = "\n".join(buffer).split("\n\n")
            for para in paragraphs:
                _render_paragraph_or_bullets(para, story, styles)
            buffer = []

    # Scan for table blocks (contiguous pipe-rows)
    for raw in lines:
        line = raw.rstrip()
        if _is_table_row(line):
            if buffer:
                flush_buffer()
            table_lines.append(line)
        else:
            if table_lines:
                flush_table()
            buffer.append(line)

    flush_table()
    flush_buffer()

    doc = SimpleDocTemplate(
        filepath, pagesize=letter,
        rightMargin=36, leftMargin=36, topMargin=48, bottomMargin=48
    )
    doc.build(story)
    return filepath


def generate_section(i: int, section: str, base_prompt: str, chat_id: str) -> str:
    """
    Ask the LLM for a single section in markdown, then render it to a PDF.
    Keeps your original prompt contract, but adds SDK compatibility.
    """
    prompt = (
        f"{base_prompt.strip()}\n\n"
        f"Write the \"{section}\" section of a white paper using markdown. Include:\n"
        f"- At least 3 level-2 headers (##)\n"
        f"- Level-3 headers (###) if needed\n"
        f"- 3+ paragraphs per topic\n"
        f"- Bullet points (• or -) where suitable\n"
        f"- Markdown tables if appropriate\n"
        f"Do NOT include the heading \"{section}\" — start with the content."
    )

    client = _get_client()

    if NEW_SDK:
        res = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a professional whitepaper writer."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=1500,
        )
        content = (res.choices[0].message.content or "").strip()
    else:
        res = client.ChatCompletion.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a professional whitepaper writer."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=1500,
        )
        content = res["choices"][0]["message"]["content"].strip()

    safe_section = re.sub(r"[^\w\-]+", "_", section).strip("_")
    filename = f"{chat_id}_{i}_{safe_section}.pdf"
    return save_pdf(filename, section, content)


def create_cover_page(chat_id: str, title: str, subtitle: Optional[str] = None,
                      author: Optional[str] = None, date_str: Optional[str] = None) -> str:
    """
    Simple cover page generator (single PDF).
    """
    styles = getSampleStyleSheet()
    story = [Spacer(1, 100)]
    story.append(Paragraph(
        f"<para align='center'><b><font size=24>{escape(title)}</font></b></para>",
        styles["Title"]
    ))

    if subtitle:
        story.append(Spacer(1, 20))
        story.append(Paragraph(
            f"<para align='center'><i><font size=16>{escape(subtitle)}</font></i></para>",
            styles["Normal"]
        ))

    if author:
        story.append(Spacer(1, 20))
        story.append(Paragraph(f"<para align='center'>{escape(author)}</para>", styles["Normal"]))

    if date_str:
        story.append(Spacer(1, 20))
        story.append(Paragraph(f"<para align='center'>{escape(date_str)}</para>", styles["Normal"]))

    # Remove this if you don't want it
    # story.append(Spacer(1, 50))
    # story.append(Paragraph("<para align='center'>Generated by AI</para>", styles["Normal"]))

    filepath = os.path.join(PDF_OUTPUT_DIR, f"{chat_id}_cover.pdf")
    SimpleDocTemplate(filepath, pagesize=letter).build(story)
    return filepath


def create_toc(chat_id: str, sections: List[str]) -> str:
    """
    Static TOC page (separate PDF). If you want a real auto-numbered TOC,
    generate the entire whitepaper in a single build using a TableOfContents
    (see previous message for a full example).
    """
    styles = getSampleStyleSheet()
    story = [Paragraph("Table of Contents", styles["Title"]), Spacer(1, 20)]
    for i, sec in enumerate(sections, 1):
        story.append(Paragraph(f"{i}. {escape(sec)}", styles["Normal"]))
        story.append(Spacer(1, 6))
    filepath = os.path.join(PDF_OUTPUT_DIR, f"{chat_id}_toc.pdf")
    SimpleDocTemplate(filepath, pagesize=letter).build(story)
    return filepath
