# Architecture

## Pipeline overview

```
TTB F 5100.31 PDF
        │
        ▼
┌───────────────────┐
│ prepare_application│  Extract form text + label image paths (PyMuPDF)
│ _sources           │  Image-only PDFs: parallel form OCR + label OCR
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ parse_ttb_pdf      │  Build LabelApplication from form text / OCR
│ _application       │  Strategies: text layer, form OCR, completed COLA layout
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ _ocr_label_artwork │  EasyOCR on front + back labels (parallel)
│ (optional retry)   │  Footer crop for ABV / net contents detail
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ extract_fields     │  Regex + fuzzy matchers for each TTB field
│ _guided            │  Application-guided verification of label OCR
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ _compare +         │  Per-field presence, match, CFR reference
│ check_compliance   │  Approval = all required checks pass
└─────────┬─────────┘
          │
          ▼
   ApplicationReviewResult
   (UI table, CLI, JSON export)
```

---

## Module responsibilities

### `label_matcher/ocr.py`

- EasyOCR reader singleton with optional GPU
- Image preprocessing: resize, histogram equalization, footer crop, sharpen
- Parallel OCR variant passes for speed (~5 s target)
- `read_form_image()` — TTB application form page
- `read_label_image()` — label artwork pages

### `label_matcher/ttb/document.py`

- PyMuPDF PDF text extraction
- Embedded label image extraction and caching
- Image-only PDF detection

### `label_matcher/ttb/pdf_parser.py` / `form_ocr_parser.py` / `completed_cola_parser.py`

Three parsing strategies, merged by priority:

1. **Text-layer PDF** — direct section extraction from form fields
2. **Form OCR** — header-anchored field parsing from scanned forms
3. **Completed COLA layout** — TTB export PDFs with pre-filled text blocks

### `label_matcher/ttb/extractors.py`

- Field extraction from label OCR text (ABV, proof, net contents, jurisdiction, warnings)
- Garbled OCR pattern recovery (e.g. `14.5%` misread as `IS SNeNcL`)
- `jurisdiction_present_on_label()` — state/country matching only
- `values_match_with_text()` — fuzzy application vs label comparison

### `label_matcher/ttb/rules.py`

- `FieldRule` definitions per product type (wine, malt, spirits)
- Dynamic required-field logic (e.g. wine ABV on label only when ≥ 14%)

### `label_matcher/ttb/reviewer.py`

- Orchestrates the full pipeline
- Smart single OCR retry when critical fields remain unreadable
- Builds `FieldComparison` checklist and approval verdict

### `label_matcher/app.py`

- Gradio Blocks UI: upload, sample dropdown, checklist table, JSON export

---

## Data model

| Type | Purpose |
|------|---------|
| `LabelApplication` | Parsed TTB form fields |
| `TtbLabelFields` | Fields extracted from label artwork |
| `FieldComparison` | One row in the TTB checklist |
| `ApplicationReviewResult` | Full review output (approved, summary, timing) |
| `ComplianceIssue` | TTB regulatory warnings/errors |

---

## Performance

| Stage | Typical time |
|-------|-------------|
| First-start OCR warmup | ~60 s (model download + load) |
| Form + label OCR (image-only PDF) | ~3 s (parallel) |
| Field extraction + comparison | < 0.5 s |
| **Total per sample** | **~5 s** (after warmup) |

Optimizations: parallel multi-label OCR, parallel primary + footer crop passes, cached prep OCR reuse, no redundant aggressive retries when fields are already readable.

---

## Extension points

- Add product types or field rules in `rules.py`
- Add garbled OCR patterns in `extractors.py`
- Add new PDF layout parsers alongside existing strategies in `form_ocr_parser.py`
