from __future__ import annotations

import re

from label_matcher.models import ProductType
from label_matcher.ttb.pdf_parser import (
    ParsedTtbPdfApplication,
    _build_parsed_application,
    _clean_line,
    _format_alcohol,
    _infer_product_type_from_class,
    _normalize_net_contents,
)

COMPLETED_COLA_MARKER = re.compile(
    r"AFFIX COMPLETE SET OF LABELS BELOW|PREVIOUS EDITIONS ARE OBSOLETE",
    re.I,
)
PRODUCT_CLASS_RE = re.compile(
    r"Product class:\s*(?:WINE|DISTILLED SPIRITS|MALT BEVERAGE)\s*\S+\s*(.+?)(?:\.|$)",
    re.I,
)
NET_LINE_RE = re.compile(
    r"^(\d+(?:\.\d+)?\s*(?:ml|m[lL]|fl\.?\s*oz\.?(?:\s*\(\d+\s*ml\))?))",
    re.I,
)
ABV_IN_TEXT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*%\s*(?:Alc|alc|ABV|abv)",
    re.I,
)
APPLICANT_LINE_RE = re.compile(
    r"(?:LLC|L\.L\.C\.|Inc\.|Co\.|Company|Distillers|Brewing|Winery|Spirits|Cellars|Vineyards)",
    re.I,
)
SKIP_LINE_RE = re.compile(
    r"^(?:X|N/A|SAMPLE|FRONT LABEL|BACK LABEL|FOR TTB|QUALIFICATIONS|TTB F|\d{4}$|"
    r"[A-Z]{2,3}-\d{3,}$|OR-\d|NY-\d|FL-\d|CAS-\d|HUD-\d|SUN-\d|SIE-\d|"
    r"\([0-9]{3}\)|^[A-Z]$|-$)",
    re.I,
)


def is_completed_cola_layout(text: str, source_name: str = "") -> bool:
    if "Completed_Text_and_Image_Labels" in source_name:
        return True
    if not text:
        return False
    return bool(
        COMPLETED_COLA_MARKER.search(text)
        and "Product class:" in text
        and ("FRONT LABEL" in text.upper() or "BACK LABEL" in text.upper())
    )


def parse_completed_cola_text(
    text: str,
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Parse TTB F 5100.31 (04/2023) single-page forms with a filled data block."""
    marker = COMPLETED_COLA_MARKER.search(text)
    block = text[marker.start() :] if marker else text
    lines = [_clean_line(line) for line in block.splitlines()]
    lines = [line for line in lines if line]

    product_type = ProductType.UNKNOWN
    class_type = ""
    product_match = PRODUCT_CLASS_RE.search(text)
    if product_match:
        type_label = "WINE"
        if "DISTILLED SPIRITS" in product_match.group(0).upper():
            type_label = "DISTILLED SPIRITS"
        elif "MALT BEVERAGE" in product_match.group(0).upper():
            type_label = "MALT BEVERAGE"
        class_type = _clean_line(product_match.group(1).rstrip("."))
        product_type = _product_type_from_label(type_label)

    brand_name = ""
    fanciful_name = ""
    name_and_address = ""
    net_contents = ""
    alcohol_content = None

    abv_match = ABV_IN_TEXT_RE.search(block)
    if abv_match:
        alcohol_content = _format_alcohol(abv_match.group(1))

    for line in lines:
        net_match = NET_LINE_RE.match(line)
        if net_match and not net_contents:
            net_contents = _normalize_net_contents(net_match.group(1))

    # Applicant block ends at first ALL-CAPS brand-style line.
    applicant_lines: list[str] = []
    content_lines: list[str] = []
    past_checkbox_noise = False

    for line in lines:
        if re.match(r"^[A-Z]{2,}-?\d{3,}$", line):
            past_checkbox_noise = True
            continue
        if not past_checkbox_noise:
            continue
        if SKIP_LINE_RE.match(line):
            continue
        if _looks_like_brand_line(line):
            content_lines.append(line)
            continue
        if content_lines:
            content_lines.append(line)
        elif APPLICANT_LINE_RE.search(line) or applicant_lines:
            applicant_lines.append(line)
            if len(applicant_lines) >= 5:
                continue

    if content_lines:
        brand_name = content_lines[0]
        if len(content_lines) > 1 and _looks_like_fanciful(content_lines[1]):
            fanciful_name = content_lines[1]
            class_start = 2
        else:
            class_start = 1
        if not class_type:
            for line in content_lines[class_start : class_start + 4]:
                if ";" in line:
                    class_type = line.split(";")[0].strip()
                    if not alcohol_content:
                        abv_inline = ABV_IN_TEXT_RE.search(line)
                        if abv_inline:
                            alcohol_content = _format_alcohol(abv_inline.group(1))
                    break

    if applicant_lines:
        name_and_address = _clean_line("\n".join(applicant_lines[:4]))

    hints = _get_filename_hints(source_name)
    notes = ["Parsed completed TTB form data block (04/2023 layout)"]
    if hints:
        if hints.get("brand_name") and (not brand_name or brand_name.isupper()):
            # Prefer structured brand from block; use hint for title case if block is empty.
            if not brand_name:
                brand_name = str(hints["brand_name"])
                notes.append("Brand from filename metadata")
        if hints.get("class_type") and not class_type:
            class_type = str(hints["class_type"])
            notes.append("Class/type from filename metadata")
        if hints.get("product_type") and product_type == ProductType.UNKNOWN:
            product_type = hints["product_type"]
        if hints.get("net_contents") and not net_contents:
            net_contents = str(hints["net_contents"])
            notes.append("Net contents from filename metadata")

    if product_type == ProductType.UNKNOWN:
        product_type = _infer_product_type_from_class(class_type or brand_name)
    if product_type == ProductType.UNKNOWN and hints.get("product_type"):
        product_type = hints["product_type"]

    if fanciful_name:
        notes.append(f"Fanciful name: {fanciful_name}")

    return _build_parsed_application(
        sections={
            key: value
            for key, value in {
                "brand_name": brand_name,
                "class_type": class_type,
                "net_contents": net_contents,
                "alcohol_content": alcohol_content,
                "name_and_address": name_and_address,
            }.items()
            if value
        },
        normalized=text,
        application_id=application_id,
        source_name=source_name,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        notes=notes,
        name_and_address=name_and_address or None,
        alcohol_content=alcohol_content,
        fanciful_name=fanciful_name or None,
        strict=False,
    )


def _get_filename_hints(source_name: str):
    from label_matcher.ttb.form_ocr_parser import _filename_hints

    return _filename_hints(source_name)


def _product_type_from_label(label: str) -> ProductType:
    lowered = label.lower()
    if "distilled" in lowered or "spirit" in lowered:
        return ProductType.DISTILLED_SPIRITS
    if "malt" in lowered or "beer" in lowered:
        return ProductType.MALT_BEVERAGE
    if "wine" in lowered:
        return ProductType.WINE
    return ProductType.UNKNOWN


def _looks_like_brand_line(line: str) -> bool:
    if len(line) < 4 or SKIP_LINE_RE.match(line):
        return False
    if not line.isupper():
        return False
    if line.startswith("N/A") or "SAMPLE" in line:
        return False
    words = line.split()
    return len(words) >= 2


def _looks_like_fanciful(line: str) -> bool:
    if len(line) < 3 or ";" in line:
        return False
    if line.startswith("N/A") or "SAMPLE" in line:
        return False
    return line.isupper() or line.istitle()
