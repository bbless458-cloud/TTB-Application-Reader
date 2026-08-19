# TTB Label Application Reviewer

**Automated verification of TTB Certificate of Label Approval (COLA) applications**

Compare fields declared on **TTB Form 5100.31** against label artwork embedded in the same PDF. The tool parses the application, OCRs front and back label images, checks TTB-required fields per product type (wine, malt beverage, distilled spirits), and reports mismatches, missing fields, and compliance issues — entirely **local**, with **no API keys**.

| | |
|---|---|
| **Author** | Braeden |
| **Version** | 1.0.0 |
| **Input** | Official TTB F 5100.31 PDF (`.pdf`) |
| **Runtime** | ~5 seconds per review (after first-start OCR warmup) |

---

## Table of contents

1. [Features](#features)
2. [Quick start](#quick-start)
3. [Project structure](#project-structure)
4. [Usage](#usage)
5. [Sample data](#sample-data)
6. [Testing](#testing)
7. [Configuration](#configuration)
8. [Documentation](#documentation)

---

## Features

- **PDF-native workflow** — upload a completed COLA PDF; form text and label images are extracted automatically
- **Multi-label OCR** — reads front and back label artwork (e.g. government warning on reverse)
- **Full TTB checklist** — brand, class/type, net contents, ABV, name & address (state/country), sulfites, country of origin, government warning
- **Smart field matching** — fuzzy OCR tolerance for garbled text; proof detected separately from ABV (no invalid proof→ABV conversion)
- **Clear failure modes** — distinguishes application vs label mismatch, unreadable artwork, and missing form declarations
- **Web UI + CLI** — Gradio interface for interactive review; `label-match` for scripting and batch runs

---

## Quick start

### Requirements

- **Python 3.10+**
- **~2 GB disk** for PyTorch and EasyOCR model weights
- **Windows, macOS, or Linux**

### 1. Setup (one time)

**Windows (PowerShell or Command Prompt):**

```powershell
cd TTB-Application-Reader
.\setup.ps1
```

Or double-click **`setup.bat`**, or from Command Prompt:

```cmd
setup.bat
```

> **Note:** Use Windows PowerShell or Command Prompt. The scripts work with the built-in Windows PowerShell 5.1 (you do not need PowerShell 7). If you see a script execution policy error, use `setup.bat` instead.

### 2. Start the web UI

**Windows:**

```powershell
.\run.ps1
```

Or double-click **`run.bat`**.

**macOS / Linux:**

```bash
./run.sh
```

Open **http://127.0.0.1:7860** in your browser.

> **Note:** The first launch downloads OCR models and may take **~1 minute**. Subsequent reviews run in about **5 seconds** each.

### 3. Review a PDF

1. Upload a TTB F 5100.31 PDF, **or** choose a bundled sample from the **Sample PDFs** accordion
2. Click **Review upload** or **Review sample**
3. Inspect the checklist table, compliance notes, and JSON export

---

## Project structure

```
label-matcher/
├── README.md                 This file
├── requirements.txt          Pip dependencies
├── pyproject.toml            Package metadata and entry points
├── setup.ps1 / setup.sh      One-time environment setup
├── run.ps1 / run.sh          Start the Gradio web UI
├── docs/
│   ├── SUBMISSION.md         Assignment submission overview
│   └── ARCHITECTURE.md       Pipeline and module design
├── label_matcher/            Application source code
│   ├── app.py                Gradio web interface
│   ├── cli.py                Command-line interface
│   ├── models.py             Data types
│   ├── ocr.py                EasyOCR wrapper and image preprocessing
│   ├── report.py             UI report formatting
│   ├── samples.py            Bundled PDF discovery
│   └── ttb/
│       ├── reviewer.py       Main review pipeline
│       ├── extractors.py     Label field extraction and matching
│       ├── rules.py          TTB field rules by product type
│       ├── compliance.py     Mandatory label requirements
│       ├── pdf_parser.py     Form text parsing (text-layer PDFs)
│       ├── form_ocr_parser.py Form parsing via OCR
│       ├── completed_cola_parser.py  Completed COLA layout support
│       ├── label_extract.py  PDF label image extraction
│       └── document.py       PyMuPDF helpers
├── scripts/
│   ├── benchmark.py          Sample benchmark runner
│   └── inspect_pdf.py        PDF structure inspector (debug)
├── samples/                  Optional demo PDFs
└── test_images/              Bundled evaluation PDFs
```

---

## Usage

### Web UI

| Command | Description |
|---------|-------------|
| `.\run.ps1` | Local UI at http://127.0.0.1:7860 |
| `.\run.ps1 -Share` | Local UI + temporary public Gradio link |
| `./run.sh --port 8080` | Custom port |

### Command line

```powershell
# Single PDF review
label-match review path\to\application.pdf

# JSON output (exit code 2 if not approved)
label-match review application.pdf --json

# Batch directory → CSV
label-match batch path\to\pdfs\ -o results.csv
```

### Benchmark

```powershell
python scripts/benchmark.py
python scripts/benchmark.py --verbose
```

---

## Sample data

Bundled evaluation PDFs live in **`test_images/`**. Additional demos can be placed in **`samples/`**. All `.pdf` files in those folders appear in the UI **Sample PDFs** dropdown after restart.

See [`test_images/README.md`](test_images/README.md) for a description of each bundled sample.

---

## Testing

Run the benchmark against all bundled samples:

```powershell
.\.venv\Scripts\python.exe scripts\benchmark.py
```

Expected behavior on the bundled set:

| Sample | Expected result |
|--------|-----------------|
| Hudson Valley IPA | Approved |
| Sierra Ridge Cabernet | Approved |
| TTB attachment (import wine) | Approved |
| Cascadia Rye | Not approved — app missing ABV; label shows proof |
| Rocky Mountain / Sunset Coast | Not approved — label ABV read; app form missing ABV |

---

## Configuration

Copy [`.env.example`](.env.example) to `.env` or set environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `LABEL_MATCH_PORT` | `7860` | Web UI port |
| `LABEL_MATCH_SHARE` | off | Enable Gradio public share link |
| `LABEL_MATCH_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` for LAN/cloud) |
| `LABEL_MATCH_USE_GPU` | auto | Set `1` to prefer CUDA OCR |

---

## Documentation

- [`docs/APPROACH.md`](docs/APPROACH.md) — project approach and development steps
- [`docs/SUBMISSION.md`](docs/SUBMISSION.md) — assignment deliverables and submission checklist
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — pipeline design and module responsibilities

---

## License

MIT License — see [LICENSE](LICENSE).
