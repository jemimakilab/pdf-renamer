"""High-level classification pipeline.

Combines PDF text extraction and LLM classification into one call.
"""
from __future__ import annotations

import logging
from pathlib import Path

from .llm_client import OllamaClassifier, LLMClassificationError
from .models import DocumentMetadata
from .pdf_processor import (
    PDFProcessingError,
    extract_text,
    read_pdf_metadata,
)

logger = logging.getLogger(__name__)


class DocumentClassifier:
    """End-to-end: PDF path in, DocumentMetadata out."""

    def __init__(self, llm: OllamaClassifier | None = None) -> None:
        self._llm = llm or OllamaClassifier()

    def classify_pdf(self, pdf_path: Path) -> DocumentMetadata:
        """Classify a single PDF.

        Raises:
            PDFProcessingError: If the PDF cannot be read.
            LLMClassificationError: If classification fails.
        """
        logger.info("Classifying %s", pdf_path.name)

        text = extract_text(pdf_path)
        pdf_meta = read_pdf_metadata(pdf_path)

        metadata = self._llm.classify(text=text, pdf_metadata=pdf_meta)
        logger.debug(
            "Classification result for %s: %s (confidence=%.2f)",
            pdf_path.name,
            metadata.titel,
            metadata.confidence,
        )
        return metadata
