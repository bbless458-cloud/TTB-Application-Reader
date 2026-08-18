from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import easyocr
import numpy as np
from PIL import Image

from label_matcher.models import OcrLine

MAX_OCR_WIDTH = 1200
MIN_OCR_WIDTH = 800
FORM_OCR_MIN_WIDTH = 1200
FORM_OCR_MAX_WIDTH = 1800
LABEL_UPSCALE_MIN_WIDTH = 900
LABEL_AGGRESSIVE_MIN_WIDTH = 1400
SMALL_LABEL_WIDTH = 800
LABEL_LOWER_UPSCALE_MIN_WIDTH = 900
FAST_LABEL_MAX_WIDTH = 1200
LARGE_LABEL_WIDTH = 1600

@lru_cache(maxsize=1)
def _get_reader() -> easyocr.Reader:
    use_gpu = os.getenv("LABEL_MATCH_USE_GPU", "").lower() in {"1", "true", "yes"}
    try:
        import torch

        if not use_gpu:
            use_gpu = torch.cuda.is_available()
    except ImportError:
        use_gpu = False
    return easyocr.Reader(["en"], gpu=use_gpu, verbose=False)


def warmup_ocr() -> None:
    """Load OCR models once so the first user request is faster."""
    _get_reader()


def _load_image(path: Path) -> np.ndarray:
    image = cv2.imread(str(path))
    if image is not None:
        return image
    pil = Image.open(path).convert("RGB")
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def _resize_for_ocr(image: np.ndarray, max_width: int | None = None) -> np.ndarray:
    limit = max_width or MAX_OCR_WIDTH
    height, width = image.shape[:2]
    if width <= limit:
        return image
    scale = limit / width
    new_size = (limit, int(height * scale))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)


def _enhance_label_for_ocr(image: np.ndarray, *, max_width: int | None = None) -> np.ndarray:
    """Preprocessing tuned for label artwork (often small, stylized type)."""
    height, width = image.shape[:2]
    if max_width is not None and width > LARGE_LABEL_WIDTH:
        resized = _resize_for_ocr(image, max_width)
    else:
        resized = _resize_for_ocr(image)
    height, width = resized.shape[:2]
    if width < LABEL_UPSCALE_MIN_WIDTH:
        scale = LABEL_UPSCALE_MIN_WIDTH / width
        resized = cv2.resize(
            resized,
            (LABEL_UPSCALE_MIN_WIDTH, int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _enhance_for_ocr(image: np.ndarray) -> np.ndarray:
    resized = _resize_for_ocr(image)
    if resized.shape[1] < MIN_OCR_WIDTH:
        scale = MIN_OCR_WIDTH / resized.shape[1]
        resized = cv2.resize(
            resized,
            (MIN_OCR_WIDTH, int(resized.shape[0] * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _label_lower_crop_variant(image: np.ndarray) -> np.ndarray | None:
    """Detail crop for ABV, net contents, and other small footer type."""
    base = _resize_for_ocr(image)
    height, width = base.shape[:2]
    if height <= 350:
        return None

    lower = base[int(height * 0.42) :, :]
    lower_scale = max(1.5, LABEL_LOWER_UPSCALE_MIN_WIDTH / max(lower.shape[1], 1))
    lower_big = cv2.resize(
        lower,
        (int(lower.shape[1] * lower_scale), int(lower.shape[0] * lower_scale)),
        interpolation=cv2.INTER_CUBIC,
    )
    gray = cv2.cvtColor(lower_big, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _enhance_label_sharpen(image: np.ndarray) -> np.ndarray:
    """Sharpen label artwork to recover small footer type (ABV, net contents)."""
    height, width = image.shape[:2]
    target_width = LABEL_AGGRESSIVE_MIN_WIDTH if width < SMALL_LABEL_WIDTH else LABEL_UPSCALE_MIN_WIDTH
    if width < target_width:
        scale = target_width / width
        image = cv2.resize(
            image,
            (target_width, int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    sharp = cv2.addWeighted(gray, 1.6, blur, -0.6, 0)
    sharp = cv2.equalizeHist(sharp)
    return cv2.cvtColor(sharp, cv2.COLOR_GRAY2BGR)


def _label_ocr_variants(image: np.ndarray, *, aggressive: bool = False) -> list[np.ndarray]:
    """Primary label pass plus optional lower detail crop — no duplicate upscales."""
    variants: list[np.ndarray] = [_enhance_label_for_ocr(image)]
    lower = _label_lower_crop_variant(image)
    if lower is not None:
        variants.append(lower)
    if aggressive:
        variants.append(_enhance_label_sharpen(image))
        sharp_lower = _label_lower_crop_variant(_enhance_label_sharpen(image))
        if sharp_lower is not None:
            variants.append(sharp_lower)
    return variants


def _run_label_ocr_variants(image: np.ndarray, *, aggressive: bool = False) -> list[OcrLine]:
    """Run label OCR passes in parallel to keep latency under ~5s on CPU."""
    variants = _label_ocr_variants(image, aggressive=aggressive)
    if len(variants) == 1:
        return _run_ocr(variants[0])

    with ThreadPoolExecutor(max_workers=len(variants)) as executor:
        line_groups = list(executor.map(_run_ocr, variants))
    return _merge_ocr_lines(line_groups)

def _merge_ocr_lines(line_groups: list[list[OcrLine]]) -> list[OcrLine]:
    merged: list[OcrLine] = []
    seen: set[str] = set()
    for lines in line_groups:
        for line in lines:
            key = line.text.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            merged.append(line)
    return merged


def _run_ocr(image: np.ndarray) -> list[OcrLine]:
    reader = _get_reader()
    lines: list[OcrLine] = []
    for bbox, text, confidence in reader.readtext(
        image,
        paragraph=False,
        min_size=8,
        text_threshold=0.5,
        low_text=0.3,
    ):
        cleaned = text.strip()
        if cleaned:
            lines.append(OcrLine(text=cleaned, confidence=float(confidence), bbox=bbox))
    return lines


def read_image_array(
    image: np.ndarray,
    *,
    product_type: str = "",
    fast: bool = False,
    aggressive: bool = False,
) -> tuple[list[OcrLine], str]:
    if aggressive:
        lines = _run_label_ocr_variants(image, aggressive=True)
        text = "\n".join(line.text for line in lines)
        if len(lines) < 8:
            lines = _merge_ocr_lines([lines, _run_ocr(_enhance_for_ocr(image))])
            text = "\n".join(line.text for line in lines)
        return lines, text

    label_max_width = FAST_LABEL_MAX_WIDTH if fast else None
    enhanced = _enhance_label_for_ocr(image, max_width=label_max_width)
    lower = _label_lower_crop_variant(image) if not fast else None
    if lower is not None:
        with ThreadPoolExecutor(max_workers=2) as executor:
            primary_future = executor.submit(_run_ocr, enhanced)
            lower_future = executor.submit(_run_ocr, lower)
            lines = _merge_ocr_lines([primary_future.result(), lower_future.result()])
    else:
        lines = _run_ocr(enhanced)
    text = "\n".join(line.text for line in lines)
    if not fast and _needs_label_detail_pass(text, product_type) and lower is None:
        lower = _label_lower_crop_variant(image)
        if lower is not None:
            lines = _merge_ocr_lines([lines, _run_ocr(lower)])
            text = "\n".join(line.text for line in lines)
    if len(lines) < 5 and aggressive:
        lines = _merge_ocr_lines([lines, _run_ocr(_enhance_for_ocr(image))])
        text = "\n".join(line.text for line in lines)
    return lines, text


def _enhance_form_region(image: np.ndarray, *, allow_downscale: bool = True) -> np.ndarray:
    """Prepare a form region for OCR."""
    height, width = image.shape[:2]
    if allow_downscale and width > FORM_OCR_MAX_WIDTH:
        image = _resize_for_ocr(image, FORM_OCR_MAX_WIDTH)
        height, width = image.shape[:2]
    if width < FORM_OCR_MIN_WIDTH:
        scale = FORM_OCR_MIN_WIDTH / width
        image = cv2.resize(
            image,
            (FORM_OCR_MIN_WIDTH, int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _enhance_form_for_ocr(image: np.ndarray) -> np.ndarray:
    return _enhance_form_region(image, allow_downscale=True)


def _form_alcohol_crop(image: np.ndarray) -> np.ndarray | None:
    """Lower form region (fields 12–13: net contents, alcohol) at full width."""
    height = image.shape[0]
    if height <= 500:
        return None
    return _enhance_form_region(image[int(height * 0.48) :, :], allow_downscale=False)


def _form_brand_crop(image: np.ndarray) -> np.ndarray | None:
    """Upper form region (brand, class/type headers)."""
    height = image.shape[0]
    if height <= 400:
        return None
    return _enhance_form_region(image[: int(height * 0.55), :], allow_downscale=True)


def _enhance_form_sharpen(image: np.ndarray) -> np.ndarray:
    """Sharpen raw form scan to recover faint typed field values."""
    height, width = image.shape[:2]
    if width < FORM_OCR_MIN_WIDTH:
        scale = FORM_OCR_MIN_WIDTH / width
        image = cv2.resize(
            image,
            (FORM_OCR_MIN_WIDTH, int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    sharp = cv2.addWeighted(gray, 1.5, blur, -0.5, 0)
    return cv2.cvtColor(sharp, cv2.COLOR_GRAY2BGR)


def _form_source_region(image: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    if height > 2000 or width > LARGE_LABEL_WIDTH:
        return image[int(height * 0.15) : int(height * 0.75), :]
    return image


def _form_fields_readable(text: str) -> bool:
    from label_matcher.ttb.extractors import _extract_alcohol

    return bool(_extract_alcohol(text))


def _form_ocr_variants(image: np.ndarray) -> list[np.ndarray]:
    """Form OCR — crop large scans to the fields band for speed and accuracy."""
    return [_enhance_form_region(_form_source_region(image), allow_downscale=False)]


def _needs_label_detail_pass(text: str, product_type: str = "") -> bool:
    """Run footer crop when net contents or ABV weren't read reliably."""
    from label_matcher.ttb.extractors import (
        ALCOHOL_CONTEXT_RE,
        GARBLED_ML_RE,
        NET_CONTENTS_RE,
        _extract_alcohol_statement,
        _extract_net_contents,
    )

    net = _extract_net_contents(text)
    alc = _extract_alcohol_statement(text)
    if not net or not alc:
        return True
    if product_type == "distilled_spirits" and alc:
        try:
            value = float(re.sub(r"[^\d.]", "", alc.split("%")[0]))
            if value < 20:
                return True
        except ValueError:
            return True
    if ALCOHOL_CONTEXT_RE.search(text) and not re.search(r"\d{2}", text):
        return True
    if not GARBLED_ML_RE.search(text) and not NET_CONTENTS_RE.search(text):
        if not re.search(r"\b750\b", text, re.I):
            return True
    return False


def read_form_image(path: Path | str) -> tuple[list[OcrLine], str]:
    """OCR a TTB application form page (image-only PDFs)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    image = _load_image(path)
    region = _form_source_region(image)
    lines = _run_ocr(_enhance_form_region(region, allow_downscale=False))
    full_text = "\n".join(line.text for line in lines)
    if not _form_fields_readable(full_text):
        lines = _merge_ocr_lines([lines, _run_ocr(_enhance_form_sharpen(region))])
        full_text = "\n".join(line.text for line in lines)
    return lines, full_text


def read_label_image(
    path: Path | str,
    *,
    product_type: str = "",
    fast: bool = False,
    aggressive: bool = False,
) -> tuple[list[OcrLine], str]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    return read_image_array(
        _load_image(path),
        product_type=product_type,
        fast=fast,
        aggressive=aggressive,
    )


def ocr_stats(lines: list[OcrLine]) -> dict[str, float | int]:
    if not lines:
        return {"line_count": 0, "avg_confidence": 0.0, "min_confidence": 0.0}
    confidences = [line.confidence for line in lines]
    return {
        "line_count": len(lines),
        "avg_confidence": sum(confidences) / len(confidences),
        "min_confidence": min(confidences),
    }
