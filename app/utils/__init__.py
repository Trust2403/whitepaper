"""
Utility module initializer for whitepaper_backend.

Exposes common utility functions and tools for easy access.
"""

from .parser import extract_text_from_file
from .chunker import chunk_text
from .logger import get_logger

__all__ = [
    "extract_text_from_file",
    "chunk_text",
    "get_logger",
]
