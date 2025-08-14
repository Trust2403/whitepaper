from typing import Optional, Dict, List
from dataclasses import dataclass

# ---------- Whitepaper Generation Schema ----------

@dataclass
class WhitepaperInput:
    title: str
    industry: str
    audience: str
    problem_statement: str
    solution_outline: str


@dataclass
class WhitepaperSection:
    section: str
    content: str


@dataclass
class WhitepaperOutput:
    sections: Dict[str, str]  # e.g., {"abstract": "...", "conclusion": "..."}


# ---------- Chat/Q&A Schema ----------

@dataclass
class ChatQuery:
    question: str
    doc_path: str


@dataclass
class ChatResponse:
    question: str
    answer: str
    context_used: List[str]


# ---------- Upload Schema ----------

@dataclass
class UploadResponse:
    filename: str
    path: str
    message: Optional[str] = "File uploaded successfully"
