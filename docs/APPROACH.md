# Project Approach

**Author:** Braeden  
**Project:** TTB Label Application Reviewer  
**Repository:** https://github.com/bbless458-cloud/TTB-Application-Reader

---

## Overview

Outsourced Cursor to create the framework and general source code to start including the OCR model used. From there, I iteratively built out the TTB compliance logic, test data, and field-matching behavior until the tool could reliably parse real COLA PDFs, read label artwork, and report pass/fail results with clear explanations.

This document describes the approach I took and the major steps completed along the way.

---

## 1. Initial framework with Cursor

The first step was to establish a working end-to-end pipeline rather than building every piece from scratch manually. Using Cursor, I had an initial framework generated that included:

- A **Python project structure** with a Gradio web UI and command-line interface
- **PDF ingestion** for official TTB F 5100.31 application files
- **EasyOCR** as the local OCR engine (no cloud API keys required)
- A basic flow: upload PDF → extract form data → OCR label images → compare fields

This gave me a runnable starting point. The early version could read some text from PDFs but did not yet enforce TTB rules accurately or handle the variety of real-world label OCR failures.

---

## 2. TTB regulations implemented one by one

Rather than trying to solve every requirement at once, I went through TTB labeling rules **field by field** and wired each into the review pipeline. For each regulation, the work generally involved:

1. Defining whether the field is **required on the application**, **required on the label**, or both
2. Adding **extraction logic** to pull the value from form text or label OCR
3. Adding **comparison logic** to detect match, mismatch, or unreadable/missing
4. Surfacing the result in the **checklist UI** with the relevant CFR reference

Fields addressed in this order included:

| Field | Focus |
|-------|--------|
| **Brand name** | Fuzzy OCR matching for stylized label type |
| **Class / type** | Product-type-specific keywords and garbled OCR recovery |
| **Net contents** | Footer OCR, ml/fl oz patterns, common misreads (e.g. 750 ml) |
| **Alcohol content (ABV)** | Strict ABV % matching; proof read separately without invalid conversion |
| **Name & address** | State/country only (not full street address), per TTB label rules |
| **Government warning** | Front + back label OCR; garbled back-label legal copy detection |
| **Sulfite declaration** | Conditional on application declaration |
| **Country of origin** | Import cases; country vs importer state on label |

Each field was tested against the sample PDFs before moving to the next. This incremental approach made it easier to isolate whether a failure was due to parsing, OCR, or rule logic.

---

## 3. Test images and sample PDFs

I built a **test set based on a real TTB application PDF** and expanded it into multiple completed COLA-style samples. The goal was to mirror what a grader or compliance reviewer would actually submit: one PDF containing both the application form and embedded label artwork.

For each sample I:

- Started from a **real TTB export layout** (form + label images)
- Created variations with **intentional errors** (missing application ABV, proof-only labels, mismatched jurisdictions)
- Created variations that should **pass review** (matching ABV, correct state/country, readable government warning)

The six bundled PDFs in `test_images/` cover:

- **Approvable:** Hudson Valley IPA, Sierra Ridge Cabernet, TTB import wine attachment
- **Expected failures:** Cascadia Rye (proof on label, no app ABV), Rocky Mountain / Sunset Coast (label ABV present, application missing ABV)

This gave me a repeatable way to verify that the tool reports the *right* problem (mismatch vs missing vs unreadable) rather than a generic failure.

---

## 4. Refining OCR and field detection

EasyOCR is pre-trained; I did not fine-tune the neural network weights. What I **did** do iteratively — with Cursor assisting on implementation — was train the **application logic** to read submissions correctly and look for the specific fields and numbers TTB cares about on the label:

- **Multi-pass OCR:** primary pass + footer crop for small ABV/net-contents type; one targeted retry when critical fields are still missing
- **Garbled-text patterns:** hand-tuned regex for common misreads (e.g. 14.5% → `IS SNeNcL`, 90 proof → `90 eroof`, garbled government warnings on back labels)
- **Application-guided extraction:** use parsed form values to verify presence on label artwork without guessing
- **Proof vs ABV separation:** label proof is reported as `90 proof (not ABV %)` so reviewers see the issue; no invalid proof÷2 conversion
- **Multi-label OCR:** OCR both front and back label images so the government warning on the reverse is included
- **Performance tuning:** parallel OCR, cached prep passes, ~5 second target per sample after warmup

Each iteration was driven by running the benchmark against `test_images/` and fixing the field that failed until the checklist matched the expected outcome.

---

## 5. Cleanup, packaging, and submission

The final phase used Cursor to **condense and clean up** the codebase without changing the approved behavior:

- Removed redundant OCR retries and duplicate code paths
- Fixed Windows PowerShell 5.1 compatibility for setup outside the IDE (`setup.bat` / `run.bat`)
- Wrote submission documentation: `README.md`, `docs/SUBMISSION.md`, `docs/ARCHITECTURE.md`
- Added `setup.ps1`, `run.ps1`, `requirements.txt`, and sample descriptions
- Pushed the complete package to GitHub: [TTB-Application-Reader](https://github.com/bbless458-cloud/TTB-Application-Reader)

---

## Design principles carried through the project

1. **PDF-only input** — matches the actual TTB submission format (form + artwork in one file)
2. **Local processing** — no external API dependencies for OCR or review
3. **Explicit failure reporting** — distinguish unreadable label vs application missing field vs true mismatch
4. **Regulation-faithful matching** — ABV must match as declared; name/address checks state/country only
5. **Repeatable evaluation** — bundled samples + `scripts/benchmark.py` for consistent testing

---

## How to reproduce the workflow

```powershell
git clone https://github.com/bbless458-cloud/TTB-Application-Reader.git
cd TTB-Application-Reader
.\setup.bat
.\run.bat
```

Open http://127.0.0.1:7860, select a sample from **Sample PDFs**, and review the checklist table.

For batch timing and expected pass/fail:

```powershell
python scripts\benchmark.py --verbose
```

---

## Summary

The project progressed from a Cursor-generated OCR framework to a focused TTB compliance reviewer by implementing regulations incrementally, building a deliberate test corpus with both passing and failing samples, iteratively improving field detection and OCR handling, and finally packaging the result for submission with clear setup and documentation.
