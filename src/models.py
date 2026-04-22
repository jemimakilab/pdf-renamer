"""Pydantic models for LLM-structured output and internal data flow."""
from __future__ import annotations

from pydantic import BaseModel, Field


class DocumentMetadata(BaseModel):
    """Result of LLM classification.

    All fields are strings (not optionals) to keep the JSON schema that Ollama
    uses simple and deterministic. Missing information is represented as an
    empty string.
    """

    hersteller: str = Field(
        "", description="Marke oder Hersteller des Produkts, z.B. 'Bauknecht', 'Miele'."
    )
    geraetetyp: str = Field(
        "", description="Art des Geräts, z.B. 'Waschmaschine', 'Toaster', 'Drucker'."
    )
    modell: str = Field(
        "", description="Modellbezeichnung, z.B. 'WA Eco 8', 'XJ-1200'."
    )
    doktyp: str = Field(
        "",
        description=(
            "Art des Dokuments, z.B. 'Bedienungsanleitung', 'Datenblatt', "
            "'Servicehandbuch', 'Garantie', 'Rechnung'."
        ),
    )
    titel: str = Field(
        "",
        description=(
            "Kurzer, prägnanter menschenlesbarer Titel des Dokuments "
            "(max. 80 Zeichen)."
        ),
    )
    sprache: str = Field(
        "", description="ISO-639-1 Sprachcode des Dokuments, z.B. 'de', 'en'."
    )
    datum: str = Field(
        "",
        description=(
            "Dokumentdatum im Format YYYY-MM-DD, falls erkennbar. Sonst leer."
        ),
    )
    confidence: float = Field(
        0.0,
        ge=0.0,
        le=1.0,
        description="Selbstbewertung 0.0-1.0 wie sicher die Extraktion ist.",
    )


class BatchItemResult(BaseModel):
    """One row in the batch review table."""

    original_path: str
    original_name: str
    proposed_name: str
    metadata: DocumentMetadata
    error: str = ""
    selected: bool = True
