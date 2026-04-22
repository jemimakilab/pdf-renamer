"""Apply naming templates and sanitize filenames."""
from __future__ import annotations

import logging
import re
import string
import unicodedata
from pathlib import PurePath

from .models import DocumentMetadata

logger = logging.getLogger(__name__)


# Characters that are invalid in filenames across Linux/Windows/macOS
_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Sequences of separator-like characters we want to collapse
_MULTI_SEP = re.compile(r"[_\-\.]{2,}")
# Leading/trailing dots, dashes, underscores, whitespace
_EDGE_NOISE = re.compile(r"^[\s._\-]+|[\s._\-]+$")

_UMLAUT_MAP = {
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "Ä": "Ae",
    "Ö": "Oe",
    "Ü": "Ue",
    "ß": "ss",
}


def apply_template(template: str, metadata: DocumentMetadata) -> str:
    """Fill a template with metadata fields and produce a clean filename stem.

    Missing fields are substituted with empty strings. Trailing separators
    from empty fields are collapsed.
    """
    fields = metadata.model_dump()
    fields.pop("confidence", None)
    sanitized = {key: _sanitize_field(str(value)) for key, value in fields.items()}

    if not sanitized.get("datum"):
        sanitized["datum"] = "undatiert"

    raw = _safe_format(template, sanitized)

    cleaned = _cleanup(raw)
    if not cleaned:
        cleaned = "unbenannt"
    return cleaned


def _safe_format(template: str, values: dict[str, str]) -> str:
    """Substitute {placeholders}; unknown ones become empty strings."""
    class _SafeDict(dict):
        def __missing__(self, key: str) -> str:
            logger.warning("Unknown placeholder '%s' in template '%s'", key, template)
            return ""

    return string.Formatter().vformat(template, (), _SafeDict(values))


def _sanitize_field(value: str) -> str:
    """Clean a single field value for use inside a filename."""
    if not value:
        return ""
    value = _replace_umlauts(value)
    value = _INVALID_CHARS.sub("", value)
    value = value.replace(" ", "-")
    value = _EDGE_NOISE.sub("", value)
    return value


def _replace_umlauts(text: str) -> str:
    """Replace German umlauts and other non-ASCII via NFKD."""
    for src, dst in _UMLAUT_MAP.items():
        text = text.replace(src, dst)
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _cleanup(stem: str) -> str:
    """Final normalization of the assembled filename stem."""
    stem = _MULTI_SEP.sub(lambda m: m.group(0)[0], stem)
    stem = _EDGE_NOISE.sub("", stem)
    # Enforce a reasonable maximum length for safety on all filesystems
    return stem[:180]


def build_filename(template: str, metadata: DocumentMetadata) -> str:
    """Return a full filename including .pdf extension."""
    stem = apply_template(template, metadata)
    return f"{stem}.pdf"


def sanitize_filename(raw: str) -> str:
    """Sanitize a user-edited filename: strip paths, clean chars, ensure .pdf.

    Uses only the final path component (defeats traversal like '../foo.pdf'),
    replaces invalid characters, collapses separators, enforces a .pdf suffix.
    """
    base = PurePath(raw.strip()).name
    if not base:
        base = "unbenannt.pdf"

    stem = base[:-4] if base.lower().endswith(".pdf") else base
    stem = _replace_umlauts(stem)
    stem = _INVALID_CHARS.sub("", stem)
    stem = stem.replace(" ", "-")
    stem = _cleanup(stem)
    if not stem:
        stem = "unbenannt"
    return f"{stem}.pdf"
