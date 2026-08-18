"""Inspect structure of a TTB PDF (pages, text, embedded images)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from label_matcher.samples import discover_sample_pdfs
from label_matcher.ttb.document import _extract_pdf_text, list_pdf_images


def main() -> None:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        samples = discover_sample_pdfs()
        if not samples:
            print("Usage: python scripts/inspect_pdf.py path/to/application.pdf")
            raise SystemExit(1)
        path = samples[0]
        print(f"No path given — using {path.name}\n")

    import fitz

    doc = fitz.open(path)
    print("pages", doc.page_count)
    for i, page in enumerate(doc):
        text = page.get_text()
        imgs = page.get_images(full=True)
        print(f"page {i + 1}: {page.rect.width:.0f}x{page.rect.height:.0f}, "
              f"{len(text)} chars text, {len(imgs)} embedded image(s)")
    doc.close()

    print("\n=== TEXT PREVIEW ===")
    full = _extract_pdf_text(path)
    print(full[:2000])
    print(f"... ({len(full)} chars total)\n")

    print("=== EMBEDDED IMAGES ===")
    for page_index, image_bytes, ext, width, height in list_pdf_images(path):
        print(f"page {page_index + 1}: {width}x{height} {ext} ({len(image_bytes)} bytes)")


if __name__ == "__main__":
    main()
