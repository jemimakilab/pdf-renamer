# PDF Renamer

**Lokale KI-basierte Klassifikation und Umbenennung von PDFs.**
Wirf eine PDF rein, ein lokal laufendes LLM (Ollama) liest die ersten Seiten,
extrahiert Metadaten und schlägt einen strukturierten Dateinamen vor.
Einzeldatei mit Review, oder Batch für ganze Ordner.

Keine Cloud, kein API-Key, keine Daten verlassen den Host — abgesehen vom
LLM-Call an dein eigenes Ollama.

> Aus `handbuch_final_v2.pdf` wird `Bauknecht_Waschmaschine_WA-Eco-8_Bedienungsanleitung.pdf`.

---

## Features

- **Einzel-Modus**: Drag-and-drop, Vorschlag prüfen, Felder korrigieren, Datei herunterladen.
- **Batch-Modus**: Ordner scannen, Review-Tabelle mit allen Vorschlägen, selektiv umbenennen.
- **Konfigurierbare Namensschemata**: Templates in `config/schemas.yaml`, live wählbar.
- **Strukturierter LLM-Output**: JSON-Schema-Constraint über Ollama, kein Parsing-Roulette.
- **OCR-Fallback**: pypdf → pdfplumber → Tesseract (Deutsch + Englisch) bei Scans.
- **Sichere Filenames**: Umlaut-Mapping, Invalid-Char-Strip, Collision-Suffixe, Path-Traversal-Schutz.
- **Lokal & privat**: alles läuft on-premise, MIT-lizenziert.

## Voraussetzungen

- Docker + Docker Compose
- [Ollama](https://ollama.com) auf dem Host oder im gleichen Docker-Netz
- Ein geladenes Modell (siehe unten)

### Modellwahl & Hardware

| Modell                  | RAM/VRAM    | Qualität            |
|-------------------------|-------------|---------------------|
| `qwen2.5:32b-instruct`  | ~20 GB      | Sehr gut (Default)  |
| `qwen2.5:7b-instruct`   | ~6 GB       | Gut, deutlich schneller |
| `llama3.1:8b`           | ~6 GB       | Solide Alternative  |

Kleineres Modell wählen per `OLLAMA_MODEL` in der `.env`.

## Quickstart

```bash
git clone <repo-url> pdf-renamer
cd pdf-renamer
cp .env.example .env
# optional: .env anpassen (Modell, Pfade)
docker compose up -d
```

UI öffnen: **http://localhost:7860**

Vorher sicherstellen, dass Ollama läuft und das gewünschte Modell geladen ist:

```bash
ollama serve         # falls nicht bereits als Service
ollama pull qwen2.5:32b-instruct
```

## Konfiguration

### `.env`

Alle Settings als Umgebungsvariablen — siehe `.env.example`.

| Variable                         | Default                              | Zweck |
|----------------------------------|--------------------------------------|-------|
| `OLLAMA_HOST`                    | `http://host.docker.internal:11434`  | Ollama-URL |
| `OLLAMA_MODEL`                   | `qwen2.5:32b-instruct`               | Modellname |
| `OLLAMA_TIMEOUT_SECONDS`         | `180`                                | Request-Timeout |
| `OCR_ENABLED`                    | `true`                               | OCR-Fallback |
| `OCR_MIN_TEXT_LENGTH`            | `200`                                | Schwelle unter der OCR greift |
| `MAX_PAGES_FOR_CLASSIFICATION`   | `3`                                  | Seiten an das LLM |
| `GRADIO_PORT`                    | `7860`                               | UI-Port |
| `HOST_INPUT_DIR` / `HOST_OUTPUT_DIR` | `./inbox` / `./outbox`           | Host-Pfade für Batch |
| `LOG_LEVEL`                      | `INFO`                               | Log-Level |

### Namensschemata

`config/schemas.yaml` definiert die verfügbaren Templates. Neue einfach ergänzen
und Container neu starten.

**Platzhalter:**
`{hersteller}` · `{geraetetyp}` · `{modell}` · `{doktyp}` · `{titel}` · `{sprache}` · `{datum}`

Unbekannte Platzhalter werden still zu leerem String. Fehlendes `{datum}` wird zu `undatiert`.

### Batch-Ordner

Für den Batch-Modus werden Host-Ordner in den Container gemountet:

```env
HOST_INPUT_DIR=/pfad/zu/zu-benennen
HOST_OUTPUT_DIR=/pfad/zu/umbenannt
```

Im Container sind diese unter `/app/inbox` und `/app/outbox` erreichbar.
Quelldateien werden **kopiert**, nicht verschoben — die Originale bleiben unverändert.

## Architektur

```
src/
├── main.py              # Entry point
├── config.py            # Env + YAML Config
├── models.py            # Pydantic-Schemas (Metadata)
├── pdf_processor.py     # Textextraktion (pypdf → pdfplumber → OCR)
├── llm_client.py        # Ollama-Wrapper mit Structured Output
├── classifier.py        # Pipeline: PDF → Text → LLM → Metadata
├── naming.py            # Templates + Filename-Sanitization
├── file_handler.py      # Safe Copy mit Collision-Handling
└── ui/
    ├── app.py           # Gradio-Komposition
    ├── single_tab.py    # Einzeldatei-UI
    └── batch_tab.py     # Batch-UI mit Review-Tabelle
```

## Entwicklung ohne Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Systempakete für OCR
sudo apt install tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng poppler-utils

python -m src.main
```

## Troubleshooting

**"Could not extract any text"**
Das PDF ist vermutlich ein reiner Scan und OCR ist deaktiviert. `OCR_ENABLED=true` setzen.

**Timeout bei der Klassifikation**
Großes Modell auf schwacher Hardware. Entweder `OLLAMA_TIMEOUT_SECONDS` hochsetzen
oder ein kleineres Modell wählen.

**Container findet Ollama nicht**
Auf Linux ist `host.docker.internal` nicht immer aufgelöst. Die `docker-compose.yml`
enthält `extra_hosts: host.docker.internal:host-gateway` — das sollte reichen.
Alternativ die Host-IP direkt in `OLLAMA_HOST` eintragen.

## Lizenz

MIT — siehe [LICENSE](LICENSE).

## Beiträge

Issues und PRs willkommen. Keine Tests vorgeschrieben, aber neue Logik in
`naming.py` / `pdf_processor.py` sollte idealerweise einen kleinen pytest-Case
mitbringen.
