"""Thin wrapper around the Ollama client with structured-output support."""
from __future__ import annotations

import json
import logging

import ollama
from pydantic import ValidationError

from .config import get_settings
from .models import DocumentMetadata

logger = logging.getLogger(__name__)


class LLMClassificationError(Exception):
    """Raised when the LLM response cannot be parsed into a DocumentMetadata."""


_SYSTEM_PROMPT = """Du bist ein Assistent, der PDF-Dokumente klassifiziert.
Extrahiere die angeforderten Metadaten aus dem gegebenen Textauszug.
Antworte ausschließlich in dem angegebenen JSON-Format.
Wenn eine Information fehlt, gib einen leeren String zurück.
Für 'confidence' bewerte selbst, wie sicher deine Extraktion ist (0.0-1.0)."""


_USER_PROMPT_TEMPLATE = """Analysiere den folgenden Dokumentauszug und extrahiere die Metadaten.

{metadata_hint}

Dokumentauszug (erste Seiten):
---
{text}
---

Gib ausschließlich ein JSON-Objekt zurück mit diesen Feldern:
- hersteller: Marke/Hersteller
- geraetetyp: Art des Geräts (z.B. Waschmaschine, Toaster)
- modell: Modellbezeichnung
- doktyp: Dokumenttyp (Bedienungsanleitung, Datenblatt, Rechnung, ...)
- titel: kurzer menschenlesbarer Titel (max. 80 Zeichen)
- sprache: ISO-Sprachcode (de, en, ...)
- datum: YYYY-MM-DD falls erkennbar, sonst ""
- confidence: 0.0-1.0 wie sicher die Extraktion ist"""


class OllamaClassifier:
    """Classifies document text using a local Ollama model."""

    def __init__(self, host: str | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self._client = ollama.Client(
            host=host or settings.ollama_host,
            timeout=settings.ollama_timeout_seconds,
        )
        self._model = model or settings.ollama_model

    def classify(
        self,
        text: str,
        pdf_metadata: dict[str, str] | None = None,
    ) -> DocumentMetadata:
        """Send the text to the LLM and parse the structured response.

        Args:
            text: Extracted text from the PDF.
            pdf_metadata: Optional PDF embedded metadata (title/author/subject)
                used as a hint in the prompt.

        Returns:
            A validated DocumentMetadata object.

        Raises:
            LLMClassificationError: If the response is invalid JSON or does
                not match the schema.
        """
        if not text.strip():
            raise LLMClassificationError("No text provided for classification")

        settings = get_settings()
        metadata_hint = _format_metadata_hint(pdf_metadata or {})
        truncated = _truncate_text(text, max_chars=settings.llm_max_input_chars)

        user_prompt = _USER_PROMPT_TEMPLATE.format(
            metadata_hint=metadata_hint,
            text=truncated,
        )

        try:
            response = self._client.chat(
                model=self._model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                format=DocumentMetadata.model_json_schema(),
                options={"temperature": 0.1},
            )
        except Exception as exc:
            raise LLMClassificationError(f"Ollama request failed: {exc}") from exc

        content = response.get("message", {}).get("content", "")
        if not content:
            raise LLMClassificationError("Empty response from LLM")

        try:
            data = json.loads(content)
            return DocumentMetadata.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.error("Failed to parse LLM response: %s", content[:500])
            raise LLMClassificationError(f"Invalid LLM response: {exc}") from exc


def _format_metadata_hint(pdf_metadata: dict[str, str]) -> str:
    """Turn embedded PDF metadata into a prompt hint if any is present."""
    relevant = {k: v for k, v in pdf_metadata.items() if v}
    if not relevant:
        return ""
    lines = ["Zusätzliche Hinweise aus den PDF-Metadaten:"]
    for key, value in relevant.items():
        lines.append(f"- {key}: {value}")
    return "\n".join(lines) + "\n"


def _truncate_text(text: str, max_chars: int) -> str:
    """Hard-truncate text to keep prompts within reasonable size."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n[... gekürzt ...]"
