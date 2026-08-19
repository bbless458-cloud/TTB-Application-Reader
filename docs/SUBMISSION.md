# Assignment Submission

**Project:** TTB Label Application Reviewer  
**Author:** Braeden  
**Date:** August 2026

---

## Overview

This project implements an automated tool for reviewing **Alcohol and Tobacco Tax and Trade Bureau (TTB)** Certificate of Label Approval (COLA) applications. Given an official **TTB Form 5100.31 PDF** containing both the application data and label artwork images, the system:

1. Parses application fields from the form (text layer or OCR)
2. Extracts and OCRs embedded label images (front and back)
3. Compares declared application values against label artwork
4. Evaluates TTB regulatory requirements per product type
5. Presents a structured pass/fail report with field-level notes

All processing runs **locally** using EasyOCR and rule-based matching — no cloud APIs or API keys are required.

---

## Deliverables

| Item | Location | Description |
|------|----------|-------------|
| Source code | `label_matcher/` | Python package — parsing, OCR, matching, UI |
| Web interface | `label_matcher/app.py` | Gradio UI for PDF upload and review |
| CLI | `label_matcher/cli.py` | `label-match review` and `label-match batch` |
| Setup scripts | `setup.ps1`, `setup.sh` | One-time virtualenv + dependency install |
| Run scripts | `run.ps1`, `run.sh` | Start the web UI |
| Documentation | `docs/README.md`, `docs/` | Setup, usage, project approach |
| Sample PDFs | `test_images/` | Six evaluation TTB application PDFs |
| Benchmark | `scripts/benchmark.py` | Automated sample test runner |

---

## Setup instructions

### Prerequisites

- Python 3.10 or newer
- ~2 GB free disk space (PyTorch + OCR models)
- Windows, macOS, or Linux

### Install

**Windows:**

```powershell
cd TTB-Application-Reader
.\setup.ps1
```

Or double-click **`setup.bat`** if PowerShell blocks scripts.

**macOS / Linux:**

```bash
cd label-matcher
chmod +x setup.sh run.sh
./setup.sh
```

### Run the application

```powershell
.\run.ps1
```

Open **http://127.0.0.1:7860**. The first start loads OCR models (~1 minute); each review thereafter takes ~5 seconds.

---

## How to evaluate

1. Start the web UI with `.\run.ps1` (or `./run.sh`)
2. Open the **Sample PDFs** accordion
3. Select a bundled PDF and click **Review sample**
4. Review the checklist table:
   - **Application (F 5100.31)** — field present on form
   - **Label artwork** — field detected on label OCR
   - **Values match** — application vs label agreement
   - **Note** — mismatch details, unreadable fields, CFR references

Alternatively, run the command-line benchmark:

```powershell
python scripts/benchmark.py --verbose
```

---

## Key design decisions

- **PDF-only input** — matches the real TTB submission format (form + artwork in one file)
- **No proof→ABV conversion** — label proof is reported separately; ABV matching requires explicit `% ABV` on both sides
- **Name & address = state/country only** — per TTB labeling rules, not full street address comparison
- **Multi-label OCR** — back-label government warnings are included in verification
- **Performance target** — parallel OCR passes; ~5 seconds per sample on CPU after warmup

---

## Submit on GitHub

**Repository:** https://github.com/bbless458-cloud/TTB-Application-Reader

After pushing, include this URL in your assignment:

```
https://github.com/bbless458-cloud/TTB-Application-Reader
```

---

- [x] Complete source code with README
- [x] Setup and run scripts for Windows and Unix
- [x] Working web UI (Gradio)
- [x] Command-line interface
- [x] Bundled sample PDFs for demonstration
- [x] Benchmark script for reproducible testing

### Packaging for upload

Zip the project **excluding** the virtual environment:

```
TTB-Application-Reader/
├── label_matcher/
├── scripts/
├── docs/
│   ├── README.md
│   ├── SUBMISSION.md
│   └── APPROACH.md
├── samples/
├── test_images/
├── requirements.txt
├── pyproject.toml
├── setup.ps1 / setup.sh
├── run.ps1 / run.sh
└── LICENSE
```

**Do not include:** `.venv/`, `__pycache__/`, `.env`, `*.egg-info/`

---

## Project approach

See [`docs/APPROACH.md`](APPROACH.md) for a narrative outline of the development process, test strategy, and design decisions.

---

## References

- [TTB — Alcohol Beverage Labeling](https://www.ttb.gov/labels)
- [TTB Form 5100.31](https://www.ttb.gov/foia/colas-online) — Application for and Certification/Exemption of Label/Bottle Approval
- 27 CFR Parts 4 (wine), 5 (distilled spirits), 7 (malt beverages)
