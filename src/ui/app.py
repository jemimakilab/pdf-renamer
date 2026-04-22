"""Gradio Blocks composition."""
from __future__ import annotations

import gradio as gr

from ..classifier import DocumentClassifier
from ..config import get_settings
from .batch_tab import build_batch_tab
from .single_tab import build_single_tab


def build_app(classifier: DocumentClassifier) -> gr.Blocks:
    """Compose the full Gradio app with single + batch tabs."""
    settings = get_settings()

    with gr.Blocks(title="PDF Renamer", theme=gr.themes.Soft()) as app:
        gr.Markdown(
            f"""
# PDF Renamer

Lokale KI-basierte Klassifikation und Umbenennung von PDFs.
Backend: **{settings.ollama_model}** via `{settings.ollama_host}`
            """.strip()
        )

        with gr.Tab("Einzeldatei"):
            build_single_tab(classifier)

        with gr.Tab("Batch (Ordner)"):
            build_batch_tab(classifier)

    return app
