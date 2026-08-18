from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Bundled demo PDFs — add files here or in test_images/
SAMPLE_SEARCH_DIRS = (
    ROOT / "samples",
    ROOT / "test_images",
)


def discover_sample_pdfs() -> list[Path]:
    """Return bundled sample PDFs shipped with the repo (deduped by filename)."""
    found: dict[str, Path] = {}
    for directory in SAMPLE_SEARCH_DIRS:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.pdf")):
            if path.is_file():
                found.setdefault(path.name, path.resolve())
    return [found[name] for name in sorted(found)]


def sample_dropdown_choices() -> list[tuple[str, str]]:
    return [(path.name, str(path)) for path in discover_sample_pdfs()]
