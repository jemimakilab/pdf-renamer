"""Gradio tab for batch classification of an entire folder.

Workflow:
1. Scan the configured input folder for PDFs.
2. Classify all (or a subset) and build a review table.
3. User inspects, unchecks rows they don't want to rename.
4. Execute: copy each selected PDF into the output folder with its new name.
"""
from __future__ import annotations

import logging
from pathlib import Path

import gradio as gr
import pandas as pd

from ..classifier import DocumentClassifier
from ..config import get_schemas, get_settings
from ..file_handler import list_pdfs, save_with_name
from ..naming import build_filename, sanitize_filename

logger = logging.getLogger(__name__)


_TABLE_COLUMNS = [
    "Übernehmen",
    "Original",
    "Neuer Name",
    "Confidence",
    "Hersteller",
    "Modell",
    "Doktyp",
    "Fehler",
]


def build_batch_tab(classifier: DocumentClassifier) -> None:
    """Construct the batch UI tab."""
    settings = get_settings()
    schemas = get_schemas()
    schema_choices = [s.name for s in schemas]
    schemas_by_name = {s.name: s for s in schemas}

    gr.Markdown(
        f"""
**Input-Ordner (Container):** `{settings.batch_input_dir}`
**Output-Ordner (Container):** `{settings.batch_output_dir}`

Die Host-Pfade werden in der `.env` konfiguriert (`HOST_INPUT_DIR`, `HOST_OUTPUT_DIR`).
        """.strip()
    )

    with gr.Row():
        schema_dropdown = gr.Dropdown(
            choices=schema_choices,
            value=schema_choices[0] if schema_choices else None,
            label="Namensschema",
        )
        limit_input = gr.Number(
            value=0,
            label="Limit (0 = alle)",
            info="Für Testläufe: nur die ersten N Dateien verarbeiten.",
            precision=0,
        )

    with gr.Row():
        scan_btn = gr.Button("Analysieren (Dry-Run)", variant="primary")
        execute_btn = gr.Button("Ausgewählte umbenennen", variant="stop")

    progress_md = gr.Markdown()

    table = gr.Dataframe(
        headers=_TABLE_COLUMNS,
        datatype=["bool", "str", "str", "str", "str", "str", "str", "str"],
        interactive=True,
        row_count=(0, "dynamic"),
        col_count=(len(_TABLE_COLUMNS), "fixed"),
        wrap=True,
    )

    def scan(schema_name: str, limit: float, progress=gr.Progress()):
        pdfs = list_pdfs(settings.batch_input_dir)
        if not pdfs:
            return (
                f"Keine PDFs in `{settings.batch_input_dir}` gefunden.",
                pd.DataFrame(columns=_TABLE_COLUMNS),
            )

        limit_int = int(limit) if limit else 0
        if limit_int > 0:
            pdfs = pdfs[:limit_int]

        schema = schemas_by_name.get(schema_name, schemas[0])
        rows = []

        for pdf_path in progress.tqdm(pdfs, desc="Klassifiziere"):
            try:
                metadata = classifier.classify_pdf(pdf_path)
                new_name = build_filename(schema.template, metadata)
                rows.append(
                    [
                        True,
                        pdf_path.name,
                        new_name,
                        f"{metadata.confidence:.2f}",
                        metadata.hersteller,
                        metadata.modell,
                        metadata.doktyp,
                        "",
                    ]
                )
            except Exception as exc:
                logger.exception("Batch item failed: %s", pdf_path.name)
                rows.append(
                    [False, pdf_path.name, "", "", "", "", "", str(exc)]
                )

        df = pd.DataFrame(rows, columns=_TABLE_COLUMNS)
        return (
            f"{len(pdfs)} Dateien analysiert. Prüfe die Vorschläge und klicke dann auf "
            "*Ausgewählte umbenennen*.",
            df,
        )

    def execute(df: pd.DataFrame):
        if df is None or df.empty:
            return "Nichts zu verarbeiten. Erst analysieren."

        saved = 0
        skipped = 0
        errors: list[str] = []

        for _, row in df.iterrows():
            if not bool(row["Übernehmen"]):
                skipped += 1
                continue
            original = str(row["Original"])
            new_name = str(row["Neuer Name"] or "")
            if not new_name:
                skipped += 1
                continue

            safe_original = Path(original).name
            source = settings.batch_input_dir / safe_original
            if not source.exists():
                errors.append(f"{original}: Quelldatei nicht gefunden")
                continue

            safe_name = sanitize_filename(new_name)
            try:
                save_with_name(source, settings.batch_output_dir, safe_name)
                saved += 1
            except Exception as exc:
                errors.append(f"{original}: {exc}")

        summary = [
            f"**Fertig.** {saved} Dateien gespeichert, {skipped} übersprungen."
        ]
        if errors:
            summary.append(f"\n\n**Fehler ({len(errors)}):**")
            summary.extend(f"- {e}" for e in errors)
        return "\n".join(summary)

    scan_btn.click(
        fn=scan,
        inputs=[schema_dropdown, limit_input],
        outputs=[progress_md, table],
    )
    execute_btn.click(
        fn=execute,
        inputs=[table],
        outputs=[progress_md],
    )
