from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PdfLabelImage:
    page_index: int
    path: Path
    width: int
    height: int
    label_type: str = ""


def load_pdf_text(path: Path) -> str:
    return _extract_pdf_text(path)


def pdf_page_text_lengths(path: Path) -> list[int]:
    try:
        import fitz
    except ImportError:
        return []

    doc = fitz.open(path)
    lengths = [len(page.get_text().strip()) for page in doc]
    doc.close()
    return lengths


def pdf_is_image_only(path: Path, *, min_chars: int = 80) -> bool:
    lengths = pdf_page_text_lengths(path)
    if not lengths:
        return True
    return sum(lengths) < min_chars


def _extract_pdf_text(path: Path) -> str:
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("PDF support requires pymupdf. Install with: pip install pymupdf") from exc

    doc = fitz.open(path)
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n\n".join(pages)


def list_pdf_images(path: Path) -> list[tuple[int, bytes, str, int, int]]:
    """Return (page_index, image_bytes, extension, width, height) for embedded PDF images."""
    try:
        import fitz
    except ImportError:
        return []

    images: list[tuple[int, bytes, str, int, int]] = []
    doc = fitz.open(path)
    for page_index, page in enumerate(doc):
        for img in page.get_images(full=True):
            xref = img[0]
            base = doc.extract_image(xref)
            if base and base.get("image"):
                ext = base.get("ext", "png")
                width = int(base.get("width") or 0)
                height = int(base.get("height") or 0)
                images.append((page_index, base["image"], ext, width, height))
    doc.close()
    return images


def _order_pdf_labels(labels: list[PdfLabelImage]) -> list[PdfLabelImage]:
    """Prefer front/brand artwork before larger back-label scans for faster OCR."""

    def sort_key(label: PdfLabelImage) -> tuple[int, int, int]:
        label_type = label.label_type.lower()
        if "front" in label_type or "brand" in label_type:
            priority = 0
        elif "back" in label_type:
            priority = 2
        else:
            priority = 1
        return (priority, label.page_index, -(label.width * label.height))

    return sorted(labels, key=sort_key)


def list_pdf_label_images(
    path: Path,
    *,
    min_pixels: int = 50_000,
    min_height: int = 300,
    skip_form_page: bool | None = None,
) -> list[PdfLabelImage]:
    """Extract label artwork images from a TTB COLA PDF, excluding form icons."""
    path = Path(path)
    temp_dir = Path(tempfile.gettempdir()) / "label-matcher" / path.stem / "labels"
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        import fitz
    except ImportError:
        return []

    if skip_form_page is None:
        skip_form_page = pdf_is_image_only(path)

    doc = fitz.open(path)
    labels: list[PdfLabelImage] = []
    label_index = 0

    for page_index, page in enumerate(doc):
        if skip_form_page and page_index == 0:
            continue

        page_text = page.get_text()
        label_type = _pdf_label_type_from_text(page_text)
        for img in page.get_images(full=True):
            xref = img[0]
            base = doc.extract_image(xref)
            if not base or not base.get("image"):
                continue
            width = int(base.get("width") or 0)
            height = int(base.get("height") or 0)
            if width * height < min_pixels or height < min_height:
                continue

            ext = base.get("ext", "png")
            label_index += 1
            out_path = temp_dir / f"label_{label_index:02d}_p{page_index + 1}.{ext}"
            out_path.write_bytes(base["image"])
            labels.append(
                PdfLabelImage(
                    page_index=page_index,
                    path=out_path,
                    width=width,
                    height=height,
                    label_type=label_type,
                )
            )
    doc.close()
    return labels


def _pdf_label_type_from_text(page_text: str) -> str:
    match = re.search(r"Image\s*Type:\s*\n?\s*(.+)", page_text, re.IGNORECASE)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return ""
