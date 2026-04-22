"""Gradio tab for single-file classification with interactive review."""
from __future__ import annotations

import logging
from pathlib import Path

import gradio as gr

from ..classifier import DocumentClassifier
from ..config import NamingSchema, get_schemas, get_settings
from ..file_handler import save_with_name
from ..models import DocumentMetadata
from ..naming import build_filename, sanitize_filename

logger = logging.getLogger(__name__)


def build_single_tab(classifier: DocumentClassifier) -> None:
    """Construct the single-file UI tab. Must be called inside a gr.Blocks."""
    schemas = get_schemas()
    schema_choices = [s.name for s in schemas]
    schemas_by_name = {s.name: s for s in schemas}

    with gr.Row():
        pdf_input = gr.File(
            label="PDF hochladen",
            file_types=[".pdf"],
            type="filepath",
        )

    schema_dropdown = gr.Dropdown(
        choices=schema_choices,
        value=schema_choices[0] if schema_choices else None,
        label="Namensschema",
        info="Siehe config/schemas.yaml",
    )

    analyze_btn = gr.Button("Analysieren", variant="primary")

    with gr.Group(visible=False) as result_group:
        gr.Markdown("### Extrahierte Metadaten")
        with gr.Row():
            hersteller_in = gr.Textbox(label="Hersteller")
            geraetetyp_in = gr.Textbox(label="Gerätetyp")
        with gr.Row():
            modell_in = gr.Textbox(label="Modell")
            doktyp_in = gr.Textbox(label="Dokumenttyp")
        with gr.Row():
            titel_in = gr.Textbox(label="Titel")
            sprache_in = gr.Textbox(label="Sprache")
        with gr.Row():
            datum_in = gr.Textbox(label="Datum")
            confidence_display = gr.Textbox(label="Confidence", interactive=False)

        gr.Markdown("### Generierter Dateiname")
        filename_preview = gr.Textbox(
            label="Vorschlag",
            info="Wird aus den Feldern oben und dem Schema erzeugt. Direkt editierbar.",
        )

        save_btn = gr.Button("Datei speichern", variant="primary")
        status = gr.Markdown()
        download = gr.File(label="Umbenannte Datei", visible=False)

    # --- Event handlers ---

    def analyze(pdf_file: str | None, schema_name: str):
        if not pdf_file:
            return _reset_outputs("Keine Datei hochgeladen.")
        try:
            metadata = classifier.classify_pdf(Path(pdf_file))
        except Exception as exc:
            logger.exception("Classification failed")
            return _reset_outputs(f"Fehler: {exc}")

        schema = schemas_by_name.get(schema_name, schemas[0])
        filename = build_filename(schema.template, metadata)

        return (
            gr.update(visible=True),
            metadata.hersteller,
            metadata.geraetetyp,
            metadata.modell,
            metadata.doktyp,
            metadata.titel,
            metadata.sprache,
            metadata.datum,
            f"{metadata.confidence:.2f}",
            filename,
            "",
        )

    def regenerate_filename(
        schema_name: str,
        hersteller: str,
        geraetetyp: str,
        modell: str,
        doktyp: str,
        titel: str,
        sprache: str,
        datum: str,
    ) -> str:
        metadata = DocumentMetadata(
            hersteller=hersteller,
            geraetetyp=geraetetyp,
            modell=modell,
            doktyp=doktyp,
            titel=titel,
            sprache=sprache,
            datum=datum,
            confidence=0.0,
        )
        schema = schemas_by_name.get(schema_name, schemas[0])
        return build_filename(schema.template, metadata)

    def save_file(pdf_file: str | None, filename: str):
        if not pdf_file or not filename:
            return "Nichts zu speichern.", gr.update(visible=False)
        safe_name = sanitize_filename(filename)
        settings = get_settings()
        try:
            target = save_with_name(Path(pdf_file), settings.batch_output_dir, safe_name)
        except Exception as exc:
            logger.exception("Saving failed")
            return f"Fehler beim Speichern: {exc}", gr.update(visible=False)
        return (
            f"Gespeichert als `{target.name}` in `{target.parent}`.",
            gr.update(value=str(target), visible=True),
        )

    analyze_btn.click(
        fn=analyze,
        inputs=[pdf_input, schema_dropdown],
        outputs=[
            result_group,
            hersteller_in,
            geraetetyp_in,
            modell_in,
            doktyp_in,
            titel_in,
            sprache_in,
            datum_in,
            confidence_display,
            filename_preview,
            status,
        ],
    )

    regen_inputs = [
        schema_dropdown,
        hersteller_in,
        geraetetyp_in,
        modell_in,
        doktyp_in,
        titel_in,
        sprache_in,
        datum_in,
    ]
    for comp in regen_inputs:
        comp.change(
            fn=regenerate_filename,
            inputs=regen_inputs,
            outputs=filename_preview,
        )

    save_btn.click(
        fn=save_file,
        inputs=[pdf_input, filename_preview],
        outputs=[status, download],
    )


def _reset_outputs(status: str) -> tuple:
    """Full 11-tuple matching analyze() outputs: group hidden, all fields empty."""
    return (gr.update(visible=False),) + ("",) * 9 + (status,)
