"""Application entry point.

Sets up logging, builds the classifier and the Gradio app, and launches it.
"""
from __future__ import annotations

import logging
import sys

from .classifier import DocumentClassifier
from .config import get_settings
from .ui.app import build_app


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)

    logger = logging.getLogger(__name__)
    logger.info("Starting PDF Renamer")
    logger.info("Ollama host: %s", settings.ollama_host)
    logger.info("Ollama model: %s", settings.ollama_model)
    logger.info("OCR enabled: %s", settings.ocr_enabled)

    classifier = DocumentClassifier()
    app = build_app(classifier)
    app.queue().launch(
        server_name=settings.gradio_server_name,
        server_port=settings.gradio_server_port,
        show_error=True,
    )


if __name__ == "__main__":
    main()
