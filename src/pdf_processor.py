"""PDF text extraction with OCR fallback.

Strategy:
1. Try pypdf first (fast, good for digital PDFs).
2. If the extracted text is too short, try pdfplumber.
3. If still too short and OCR is enabled, use pdf2image + pytesseract.

Only the first N pages are extracted, controlled by settings.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pdfplumber
import pypdf

from .config import get_settings

logger = logging.getLogger(__name__)


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be processed at all."""


def extract_text(pdf_path: Path, max_pages: int | None = None) -> str:
    """Extract text from a PDF, trying multiple strategies.

    Args:
        pdf_path: Path to the PDF file.
        max_pages: Override for the maximum number of pages. If None, uses the
            configured default from settings.

    Returns:
        Extracted text. May be empty if all strategies fail.

    Raises:
        PDFProcessingError: If the PDF cannot be opened at all.
    """
    settings = get_settings()
    limit = max_pages or settings.max_pages_for_classification

    text = _try_pypdf(pdf_path, limit)
    if len(text.strip()) >= settings.ocr_min_text_length:
        logger.debug("pypdf extraction sufficient: %d chars", len(text))
        return text

    logger.debug("pypdf yielded %d chars, trying pdfplumber", len(text))
    text = _try_pdfplumber(pdf_path, limit)
    if len(text.strip()) >= settings.ocr_min_text_length:
        logger.debug("pdfplumber extraction sufficient: %d chars", len(text))
        return text

    if settings.ocr_enabled:
        logger.info(
            "Text extraction yielded only %d chars, falling back to OCR for %s",
            len(text.strip()),
            pdf_path.name,
        )
        ocr_text = _try_ocr(pdf_path, limit)
        if len(ocr_text.strip()) > len(text.strip()):
            return ocr_text

    if not text.strip():
        raise PDFProcessingError(
            f"Could not extract any text from {pdf_path.name}"
        )
    return text


def _try_pypdf(pdf_path: Path, max_pages: int) -> str:
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        pages = reader.pages[:max_pages]
        return "\n".join(page.extract_text() or "" for page in pages)
    except Exception as exc:
        logger.debug("pypdf failed on %s: %s", pdf_path.name, exc)
        return ""


def _try_pdfplumber(pdf_path: Path, max_pages: int) -> str:
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            pages = pdf.pages[:max_pages]
            return "\n".join(page.extract_text() or "" for page in pages)
    except Exception as exc:
        logger.debug("pdfplumber failed on %s: %s", pdf_path.name, exc)
        return ""


def _try_ocr(pdf_path: Path, max_pages: int) -> str:
    """OCR fallback using pdf2image + pytesseract. Imported lazily."""
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError as exc:
        logger.warning("OCR libraries unavailable: %s", exc)
        return ""

    try:
        last_page = _clamp_last_page(pdf_path, max_pages)
        images = convert_from_path(
            str(pdf_path), first_page=1, last_page=last_page, dpi=200
        )
        parts = []
        for img in images:
            parts.append(pytesseract.image_to_string(img, lang="deu+eng"))
        return "\n".join(parts)
    except Exception as exc:
        logger.warning("OCR failed on %s: %s", pdf_path.name, exc)
        return ""


def _clamp_last_page(pdf_path: Path, max_pages: int) -> int:
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        total = len(reader.pages)
    except Exception:
        return max_pages
    return min(max_pages, total) if total > 0 else max_pages


def read_pdf_metadata(pdf_path: Path) -> dict[str, str]:
    """Read embedded PDF metadata if available."""
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        meta = reader.metadata or {}
        return {
            "title": (meta.get("/Title") or "").strip(),
            "author": (meta.get("/Author") or "").strip(),
            "subject": (meta.get("/Subject") or "").strip(),
        }
    except Exception as exc:
        logger.debug("Metadata read failed for %s: %s", pdf_path.name, exc)
        return {"title": "", "author": "", "subject": ""}
