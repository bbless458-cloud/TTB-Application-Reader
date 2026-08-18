from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from label_matcher.models import OcrLine
from label_matcher.ttb.completed_cola_parser import is_completed_cola_layout
from label_matcher.ttb.form_ocr_parser import _filename_hints
from label_matcher.ttb.document import (
    _order_pdf_labels,
    list_pdf_label_images,
    load_pdf_text,
    pdf_is_image_only,
)

PDF_SUFFIX = ".pdf"


@dataclass(frozen=True)
class ApplicationSources:
    form_text: str
    label_path: Path
    label_paths: list[Path]
    extract_method: str
    notes: list[str]
    form_ocr_lines: list[OcrLine] | None = None
    fast_label_ocr: bool = False
    label_ocr_lines: list[OcrLine] | None = None
    label_ocr_text: str | None = None


def prepare_application_sources(application_path: Path) -> ApplicationSources:
    """Resolve TTB F 5100.31 PDF form text and front label artwork for review."""
    application_path = Path(application_path)
    if application_path.suffix.lower() != PDF_SUFFIX:
        raise ValueError(
            f"Unsupported file '{application_path.name}'. "
            "Only official TTB F 5100.31 PDF uploads (.pdf) are supported."
        )
    return _prepare_pdf_application(application_path)


def _prepare_pdf_application(application_path: Path) -> ApplicationSources:
    image_only = pdf_is_image_only(application_path)
    labels = _order_pdf_labels(
        list_pdf_label_images(application_path, skip_form_page=image_only)
    )
    if not labels:
        raise ValueError(
            f"No label artwork found in PDF '{application_path.name}'. "
            "Expected label images on pages 2+ of TTB F 5100.31."
        )

    form_text = load_pdf_text(application_path)
    hints = _filename_hints(application_path.name)
    if is_completed_cola_layout(form_text, application_path.name) and len(labels) > 1:
        primary = _select_front_label(labels, hints)
        labels = [primary] + [label for label in labels if label.path != primary.path]
        notes_extra = "Selected front label artwork (largest image on page)"
    else:
        primary = labels[0]
        notes_extra = ""

    notes = [f"Parsed TTB F 5100.31 PDF ({len(labels)} label image(s))"]
    if notes_extra:
        notes.append(notes_extra)
    if image_only:
        notes.append("Image-only PDF detected (form page will be OCR'd)")

    for label in labels:
        detail = f"  Page {label.page_index + 1}: {label.width}x{label.height}"
        if label.label_type:
            detail += f" ({label.label_type})"
        notes.append(detail)

    primary = labels[0]
    all_label_paths = [label.path for label in labels]
    notes.append(f"Using primary label artwork for OCR: page {primary.page_index + 1}")
    if len(all_label_paths) > 1:
        notes.append(f"OCR includes {len(all_label_paths)} label image(s) (front + back)")

    form_ocr_lines = None
    label_ocr_lines = None
    label_ocr_text = None
    fast_label_ocr = False
    if hints:
        notes.append("Filename metadata supplements form fields")
    if image_only:
        from concurrent.futures import ThreadPoolExecutor

        from label_matcher.ocr import read_form_image, read_label_image

        form_page_image = _extract_form_page_image(application_path)
        product_type_hint = ""
        if hints and hints.get("product_type"):
            ptype = hints["product_type"]
            product_type_hint = ptype.value if hasattr(ptype, "value") else str(ptype)

        with ThreadPoolExecutor(max_workers=min(4, len(all_label_paths) + 1)) as executor:
            form_future = executor.submit(read_form_image, form_page_image)
            label_futures = [
                executor.submit(
                    read_label_image,
                    label_path,
                    product_type=product_type_hint,
                )
                for label_path in all_label_paths
            ]
            form_ocr_lines, form_text = form_future.result()
            label_groups = [future.result() for future in label_futures]
            label_ocr_lines = []
            text_blocks = []
            for index, (lines, text) in enumerate(label_groups, start=1):
                label_ocr_lines.extend(lines)
                if text.strip():
                    text_blocks.append(f"--- Label {index} ---\n{text}")
            label_ocr_text = "\n\n".join(text_blocks)

        notes.append(f"Form OCR: {len(form_ocr_lines)} lines from page 1")
        notes.append(f"Label OCR: {len(label_ocr_lines)} lines ({len(all_label_paths)} image(s))")

    return ApplicationSources(
        form_text=form_text,
        label_path=primary.path,
        label_paths=all_label_paths,
        extract_method="embedded_pdf_labels",
        notes=notes,
        form_ocr_lines=form_ocr_lines,
        fast_label_ocr=fast_label_ocr,
        label_ocr_lines=label_ocr_lines,
        label_ocr_text=label_ocr_text,
    )


def _select_front_label(labels, hints: dict | None):
    """Pick the front/product label when multiple images share one PDF page."""
    if len(labels) == 1:
        return labels[0]
    if hints:
        return max(labels, key=lambda label: label.width * label.height)

    from label_matcher.ocr import read_label_image

    best = labels[0]
    best_score = float("-inf")
    product_words = (
        "rum", "whiskey", "whisky", "ipa", "ale", "cabernet", "wine",
        "menthe", "liqueur", "sauvignon", "merlot", "champagne",
    )
    for label in labels:
        _, text = read_label_image(label.path, fast=True)
        lowered = text.lower()
        score = 0
        if "%" in text or "alc" in lowered:
            score += 4
        if "ml" in lowered or "fl" in lowered or "oz" in lowered:
            score += 3
        if "proof" in lowered:
            score += 4
        if any(word in lowered for word in product_words):
            score += 5
        if any(
            phrase in lowered
            for phrase in ("warning", "surgeon", "pregnancy", "recycle", "government")
        ):
            score -= 10
        if score > best_score:
            best = label
            best_score = score
    return best


def _extract_form_page_image(application_path: Path) -> Path:
    """Return cached embedded image path for PDF page 1 (application form)."""
    labels = list_pdf_label_images(application_path, skip_form_page=False)
    for label in labels:
        if label.page_index == 0:
            return label.path
    raise ValueError(
        f"No form page image found in PDF '{application_path.name}'."
    )
