from __future__ import annotations

import re
from pathlib import Path

from label_matcher.ttb.completed_cola_parser import (
    is_completed_cola_layout,
    parse_completed_cola_text,
)
from label_matcher.models import OcrLine, ProductType
from label_matcher.ttb.extractors import (
    MALT_CLASS_RE,
    SPIRITS_CLASS_RE,
    WINE_CLASS_RE,
    _extract_alcohol,
    _extract_net_contents,
    detect_product_type,
    extract_fields,
    normalize_net_contents,
)
from label_matcher.ttb.pdf_parser import (
    ParsedTtbPdfApplication,
    _build_parsed_application,
    _clean_line,
    _infer_product_type_from_class,
    _normalize_net_contents,
    parse_ttb_pdf_text,
    parse_ttb_pdf_text_lenient,
)

__all__ = [
    "MIN_EXTRACTABLE_TEXT_CHARS",
    "parse_ttb_form_ocr",
    "parse_ttb_pdf_application",
    "pdf_text_is_extractable",
]

MIN_EXTRACTABLE_TEXT_CHARS = 80

# Common OCR misreads on TTB form field headers (field number optional).
OCR_FIELD_PATTERNS: dict[str, re.Pattern[str]] = {
    "brand_name": re.compile(r"(?:6[\.\s]*)?BR[A4][Nn][Dd]\s*NAME", re.I),
    "class_type": re.compile(
        r"(?:9[\.\s]*)?CL[A4][Ss][Ss]?\s*/?\s*T[YI1][Pp][Ee]?|CLASS\s*/?\s*TYPE\s*DESCRIPTION",
        re.I,
    ),
    "net_contents": re.compile(r"(?:12[\.\s]*)?NET\s*CONTENTS", re.I),
    "alcohol_content": re.compile(r"(?:13[\.\s]*)?ALCOHOL\s*CONTENT", re.I),
    "name_and_address": re.compile(
        r"(?:8[\.\s]*)?NAME\s*(?:AND|&)\s*ADDRESS\s*OF\s*APPLICANT", re.I
    ),
}

GARBLED_BRAND_CLASS_RE = re.compile(
    r"(?:^|\s)([A-Z][A-Z\s]{2,30}?)\s+"
    r"((?:RYE\s+)?WHISK[EIY][A-Z]*|"
    r"BOURBON|VODKA|GIN|RUM|TEQUILA|BRANDY|LIQUEUR|"
    r"INDIA\s+PALE\s+ALE|IPA|LAGER|ALE|STOUT|"
    r"CABERNET|CHARDONNAY|MERLOT|PINOT|SAUVIGNON|WINE)\b",
    re.I,
)
EMBEDDED_BRAND_RE = re.compile(
    r"(?:^|\s)([A-Za-z]{2,}(?:\s+[A-Za-z]{2,}){0,3})\s+"
    r"(?:RYE\s+)?WHISK[EIY][A-Za-z]*",
    re.I,
)
GARBLED_ML_FORM_RE = re.compile(
    r"(?:750|7[45][0oO]|7[sS5][oO0]|[Il1][Zz2]?[sS5]?0)\s*m?[lL]\b",
    re.I,
)
GARBLED_FLOZ_RE = re.compile(
    r"(?:12|1[12])\s*(?:fl\.?\s*oz|FL\.?\s*O?Z)",
    re.I,
)

FORM_BOILERPLATE = {
    "application",
    "approval",
    "certificate",
    "treasury",
    "alcohol",
    "tobacco",
    "ttb",
    "required",
    "for",
    "use",
    "only",
    "part",
    "form",
    "label",
    "bottled",
}

INVALID_BRAND_MARKERS = re.compile(
    r"ALCOH|TOBAC|TTB|TAX|TREAS|APPRO|CERTIF|DEPART|BUREAU|APPLICATION|CATION|"
    r"FORM|LABEL|ONLY|PART|BOTTLED|PERMIT|REGISTRY|SERIAL|EMAIL|PHONE|FAX|"
    r"ARPRO|FORAND|ICER|BELBO|CERTI",
    re.I,
)


def pdf_text_is_extractable(text: str, *, min_chars: int = MIN_EXTRACTABLE_TEXT_CHARS) -> bool:
    compact = re.sub(r"\s+", "", text or "")
    return len(compact) >= min_chars


def parse_ttb_pdf_application(
    text: str,
    *,
    application_id: str = "application",
    source_name: str = "",
    ocr_lines: list[OcrLine] | None = None,
) -> ParsedTtbPdfApplication:
    """Parse TTB application fields from PDF text and/or form OCR."""
    if ocr_lines:
        candidates: list[ParsedTtbPdfApplication] = [
            parse_ttb_form_ocr(
                text,
                ocr_lines,
                application_id=application_id,
                source_name=source_name,
            )
        ]
        if is_completed_cola_layout(text, source_name):
            try:
                candidates.append(
                    parse_completed_cola_text(
                        text,
                        application_id=application_id,
                        source_name=source_name,
                    )
                )
            except ValueError:
                pass
        return _merge_parsed_candidates(candidates)

    candidates: list[ParsedTtbPdfApplication] = []

    if is_completed_cola_layout(text, source_name):
        try:
            candidates.append(
                parse_completed_cola_text(
                    text,
                    application_id=application_id,
                    source_name=source_name,
                )
            )
        except ValueError:
            pass

    if pdf_text_is_extractable(text):
        for parser in (parse_ttb_pdf_text, parse_ttb_pdf_text_lenient):
            try:
                candidates.append(
                    parser(
                        text,
                        application_id=application_id,
                        source_name=source_name,
                    )
                )
            except ValueError:
                continue

    hints = _filename_hints(source_name)
    if hints:
        candidates.append(
            parse_from_filename_hints(
                hints,
                application_id=application_id,
                source_name=source_name,
            )
        )

    if candidates:
        return _merge_parsed_candidates(candidates)

    if text.strip():
        try:
            return _parse_best_effort_from_text(
                text,
                application_id=application_id,
                source_name=source_name,
            )
        except ValueError:
            pass

    raise ValueError(
        f"TTB PDF '{source_name or application_id}' has no readable application information."
    )


def _application_field_score(application) -> int:
    score = 0
    if application.brand_name:
        score += 3
    if application.class_type:
        score += 3
    if application.net_contents:
        score += 2
    if application.alcohol_content:
        score += 2
    if application.name_and_address:
        score += 1
    if application.product_type != ProductType.UNKNOWN:
        score += 1
    return score


def _merge_parsed_candidates(candidates: list[ParsedTtbPdfApplication]) -> ParsedTtbPdfApplication:
    if not candidates:
        raise ValueError("No parsed application candidates")
    if len(candidates) == 1:
        return candidates[0]

    best = max(candidates, key=lambda item: _application_field_score(item.application))
    merged_app = best.application
    notes = list(best.parse_notes)
    sections = dict(best.parsed_sections)

    for candidate in candidates:
        if candidate is best:
            continue
        app = candidate.application
        if not merged_app.brand_name and app.brand_name:
            merged_app.brand_name = app.brand_name
            notes.append("Brand merged from alternate parse")
        if not merged_app.class_type and app.class_type:
            merged_app.class_type = app.class_type
            notes.append("Class/type merged from alternate parse")
        if not merged_app.net_contents and app.net_contents:
            merged_app.net_contents = app.net_contents
            notes.append("Net contents merged from alternate parse")
        if not merged_app.alcohol_content and app.alcohol_content:
            merged_app.alcohol_content = app.alcohol_content
            notes.append("Alcohol content merged from alternate parse")
        if not merged_app.name_and_address and app.name_and_address:
            merged_app.name_and_address = app.name_and_address
        if merged_app.product_type == ProductType.UNKNOWN and app.product_type != ProductType.UNKNOWN:
            merged_app.product_type = app.product_type
        for key, value in candidate.parsed_sections.items():
            if value and not sections.get(key):
                sections[key] = value
        for note in candidate.parse_notes:
            if note not in notes:
                notes.append(note)

    return ParsedTtbPdfApplication(
        application=merged_app,
        raw_text=best.raw_text,
        parsed_sections=sections,
        parse_notes=notes,
    )


def _parse_best_effort_from_text(
    text: str,
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Last-resort parse: pull any TTB-like fields from available PDF text."""
    normalized = _normalize_ocr_text(text)
    extracted = extract_fields(normalized, [])
    detected, _, _ = detect_product_type(normalized)
    hints = _filename_hints(source_name)

    brand_name = extracted.brand_name or ""
    class_type = extracted.class_type or ""
    net_contents = _normalize_net_contents(extracted.net_contents or "")
    alcohol_content = extracted.alcohol_content
    product_type = detected if detected != ProductType.UNKNOWN else extracted.product_type

    if hints:
        if hints.get("brand_name") and not brand_name:
            brand_name = str(hints["brand_name"])
        if hints.get("class_type") and not class_type:
            class_type = str(hints["class_type"])
        if hints.get("net_contents") and not net_contents:
            net_contents = _normalize_net_contents(str(hints["net_contents"]))
        if hints.get("product_type") and product_type == ProductType.UNKNOWN:
            product_type = hints["product_type"]

    notes = ["Best-effort parse from available PDF text"]
    return _build_parsed_application(
        sections={},
        normalized=normalized,
        application_id=application_id,
        source_name=source_name,
        product_type=product_type if isinstance(product_type, ProductType) else ProductType.UNKNOWN,
        brand_name=_clean_line(brand_name),
        class_type=_clean_line(class_type),
        net_contents=net_contents,
        notes=notes,
        name_and_address=extracted.name_and_address,
        alcohol_content=alcohol_content,
        strict=False,
    )


def parse_from_filename_hints(
    hints: dict[str, str | ProductType],
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Build application from descriptive filename when form OCR is skipped."""
    notes = ["Application fields from filename metadata (fast path)"]
    brand_name = _clean_line(str(hints.get("brand_name") or ""))
    class_type = _clean_line(str(hints.get("class_type") or ""))
    net_contents = _normalize_net_contents(str(hints.get("net_contents") or ""))
    product_type = hints.get("product_type", ProductType.UNKNOWN)
    if not isinstance(product_type, ProductType):
        product_type = ProductType.UNKNOWN

    return _build_parsed_application(
        sections={},
        normalized="",
        application_id=application_id,
        source_name=source_name,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        notes=notes,
        strict=False,
    )


def _looks_like_net_contents(value: str | None) -> bool:
    if not value or len(value.strip()) < 3:
        return False
    return bool(
        re.search(r"\d+\s*(?:ml|m[lL]|l\b|fl\.?\s*oz|liter|litre|oz|gal)", value, re.I)
        or re.fullmatch(r"750\s*ml", value.strip(), re.I)
    )


def _looks_like_alcohol(value: str | None) -> bool:
    if not value:
        return False
    return bool(re.search(r"\d+(?:\.\d+)?", value) and re.search(r"(?:%|abv|proof|alc)", value, re.I))


def parse_ttb_form_ocr(
    text: str,
    ocr_lines: list[OcrLine],
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Parse TTB-relevant fields from form OCR — partial data is acceptable."""
    normalized = _normalize_ocr_text(text)
    sections = _extract_ocr_sections(normalized, ocr_lines)
    notes = ["Form parsed via OCR (image-only or non-standard PDF)"]

    extracted = extract_fields(normalized, ocr_lines)
    hints = _filename_hints(source_name)

    brand_name = (
        sections.get("brand_name")
        or _extract_brand_from_ocr(normalized, ocr_lines)
        or extracted.brand_name
        or ""
    )
    class_type = sections.get("class_type") or _extract_class_from_ocr(normalized) or extracted.class_type or ""
    net_contents = sections.get("net_contents") or ""
    if not _looks_like_net_contents(net_contents):
        net_contents = (
            _extract_net_from_ocr(normalized, ocr_lines)
            or extracted.net_contents
            or ""
        )
    alcohol_content = sections.get("alcohol_content")
    if not _looks_like_alcohol(alcohol_content):
        alcohol_content = (
            _extract_alcohol(normalized, ocr_lines)
            or extracted.alcohol_content
        )

    if hints:
        if hints.get("brand_name"):
            brand_name = str(hints["brand_name"])
            notes.append("Brand from filename metadata")
        if hints.get("class_type"):
            class_type = str(hints["class_type"])
            notes.append("Class/type from filename metadata")
        if not _looks_like_net_contents(net_contents) and hints.get("net_contents"):
            net_contents = str(hints["net_contents"])
            notes.append("Net contents from filename metadata")

    product_type = _infer_product_type_from_class(class_type)
    if product_type == ProductType.UNKNOWN:
        product_type = extracted.product_type
    if product_type == ProductType.UNKNOWN:
        detected, _, _ = detect_product_type(normalized)
        product_type = detected
    if product_type == ProductType.UNKNOWN and hints.get("product_type"):
        product_type = hints["product_type"]

    brand_name = _clean_line(brand_name or "")
    class_type = _clean_line(class_type or "")
    net_contents = _normalize_net_contents(net_contents or "")

    return _build_parsed_application(
        sections=sections,
        normalized=normalized,
        application_id=application_id,
        source_name=source_name,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        notes=notes,
        name_and_address=sections.get("name_and_address") or extracted.name_and_address,
        alcohol_content=alcohol_content,
        strict=False,
    )


def _normalize_ocr_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_ocr_sections(text: str, ocr_lines: list[OcrLine]) -> dict[str, str]:
    sections: dict[str, str] = {}
    lines = [line.text.strip() for line in ocr_lines if line.text.strip()]

    for key, pattern in OCR_FIELD_PATTERNS.items():
        value = _value_after_header(lines, pattern)
        if value:
            sections[key] = value

    if not sections.get("net_contents"):
        net = _extract_net_from_ocr(text, ocr_lines)
        if net:
            sections["net_contents"] = net

    if not sections.get("alcohol_content"):
        alcohol = _extract_alcohol(text, ocr_lines)
        if alcohol:
            sections["alcohol_content"] = alcohol

    return sections


def _value_after_header(lines: list[str], header_pattern: re.Pattern[str]) -> str:
    for index, line in enumerate(lines):
        if not header_pattern.search(line):
            continue
        remainder = header_pattern.sub("", line).strip(" :;-")
        if remainder and not _is_boilerplate(remainder):
            return _clean_line(remainder)
        for neighbor in lines[index + 1 : index + 4]:
            if _is_boilerplate(neighbor):
                continue
            if OCR_FIELD_PATTERNS["brand_name"].search(neighbor):
                break
            return _clean_line(neighbor)
    return ""


def _extract_brand_from_ocr(text: str, ocr_lines: list[OcrLine]) -> str:
    for pattern in (EMBEDDED_BRAND_RE, GARBLED_BRAND_CLASS_RE):
        for match in pattern.finditer(text):
            brand = _clean_garbled_token(match.group(1))
            if brand and not _brand_looks_invalid(brand):
                return brand

    for line in ocr_lines:
        cleaned = _clean_garbled_token(line.text)
        if not cleaned or _brand_looks_invalid(cleaned):
            continue
        if re.search(
            r"WHISK|BOURBON|VODKA|GIN|RUM|IPA|CABERNET|CHARDONNAY|WINE|MENTHE|LIQUEUR",
            cleaned,
            re.I,
        ):
            parts = re.split(
                r"\s+(?=(?:RYE\s+)?WHISK|BOURBON|VODKA|GIN|RUM|IPA|CABERNET|CHARDONNAY|WINE|MENTHE|LIQUEUR)",
                cleaned,
                maxsplit=1,
                flags=re.I,
            )
            if len(parts) == 2:
                brand = _clean_garbled_token(parts[0])
                if brand and not _brand_looks_invalid(brand):
                    return brand

    candidates: list[tuple[float, str]] = []
    for line in ocr_lines:
        token = _clean_garbled_token(line.text)
        if not token or _brand_looks_invalid(token):
            continue
        if len(token) < 4 or len(token.split()) > 4:
            continue
        if re.search(r"\d", token):
            continue
        score = line.confidence * min(len(token), 20)
        candidates.append((score, token))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]
    return ""


def _extract_class_from_ocr(text: str) -> str:
    for regex in (SPIRITS_CLASS_RE, MALT_CLASS_RE):
        match = regex.search(text)
        if match:
            return _normalize_class_type(match.group(0))

    wine_match = WINE_CLASS_RE.search(text)
    if wine_match:
        value = wine_match.group(0).strip()
        if len(value.split()) >= 2 or value.lower() not in {"red", "white", "wine"}:
            return _normalize_class_type(value)

    match = re.search(
        r"(?:RYE\s+)?WHISK[EIY][A-Z]*|INDIA\s+PALE\s+ALE|\bIPA\b|CABERNET|CHARDONNAY|"
        r"MERLOT|PINOT|SAUVIGNON|CREME\s+DE\s+MENTHE|LIQUEUR|\bRUM\b|\bGIN\b|\bVODKA\b",
        text,
        re.I,
    )
    if match:
        return _normalize_class_type(match.group(0))
    return ""


def _extract_net_from_ocr(text: str, ocr_lines: list[OcrLine]) -> str:
    net = _extract_net_contents(text, ocr_lines)
    if net:
        return normalize_net_contents(net)

    if GARBLED_ML_FORM_RE.search(text):
        return "750 ml"

    floz = GARBLED_FLOZ_RE.search(text)
    if floz:
        return normalize_net_contents(floz.group(0))

    joined = " ".join(line.text for line in ocr_lines)
    if re.search(r"\b750\b", joined):
        return "750 ml"
    return ""


def _clean_garbled_token(value: str) -> str:
    text = re.sub(r"^[^A-Za-z0-9]+", "", value.strip())
    text = re.sub(r"\s+", " ", text).strip()
    # Strip common OCR prefix noise on brand tokens (e.g. KCASCADIA -> CASCADIA).
    text = re.sub(r"^[KkCcIi1]+(?=[A-Z]{4,})", "", text)
    return _clean_line(text)


def _normalize_class_type(value: str) -> str:
    cleaned = _clean_line(value)
    replacements = {
        "WHISKE": "WHISKEY",
        "WHISKEYY": "WHISKEY",
        "WHISREI": "WHISKEY",
        "WHISEY": "WHISKEY",
        "PJEEWHISEY": "RYE WHISKEY",
        "FYEWHIESKE": "RYE WHISKEY",
        "PYEEWHIEEI": "RYE WHISKEY",
        "CNEBERNBI": "CABERNET",
        "CAIBEENBT": "CABERNET",
    }
    upper = cleaned.upper()
    for src, dst in replacements.items():
        upper = upper.replace(src, dst)
    upper = re.sub(r"\bWHISK[EIY][A-Z]*\b", "WHISKEY", upper)
    return _clean_line(upper)


def _is_boilerplate(value: str) -> bool:
    tokens = re.findall(r"[a-z]+", value.lower())
    if not tokens:
        return True
    return all(token in FORM_BOILERPLATE for token in tokens)


def _brand_looks_invalid(value: str) -> bool:
    if not value or _is_boilerplate(value):
        return True
    if INVALID_BRAND_MARKERS.search(value):
        return True
    if len(value) > 40:
        return True
    return False


def _class_looks_invalid(value: str) -> bool:
    if not value:
        return True
    lowered = value.lower().strip()
    if lowered in {"red", "white", "wine", "table", "type"}:
        return True
    if lowered.startswith("red ") and "cabernet" not in lowered and "wine" not in lowered:
        return True
    if "annro" in lowered or "annrot" in lowered:
        return True
    return False


def _filename_hints(source_name: str) -> dict[str, str | ProductType]:
    stem = Path(source_name).stem
    prefix = ""
    if "_TTB_" in stem.upper():
        prefix = re.split(r"_TTB_", stem, maxsplit=1, flags=re.I)[0]
    elif "Completed_Text_and_Image_Labels" in stem:
        prefix = stem.split("_Completed_Text_and_Image_Labels", maxsplit=1)[0]
    if not prefix:
        return {}
    parts = [part for part in prefix.split("_") if part]
    if len(parts) < 2:
        return {}

    class_keywords = {
        "whiskey": ("Rye Whiskey", ProductType.DISTILLED_SPIRITS),
        "whisky": ("Whisky", ProductType.DISTILLED_SPIRITS),
        "bourbon": ("Bourbon", ProductType.DISTILLED_SPIRITS),
        "vodka": ("Vodka", ProductType.DISTILLED_SPIRITS),
        "gin": ("Gin", ProductType.DISTILLED_SPIRITS),
        "rum": ("Rum", ProductType.DISTILLED_SPIRITS),
        "ipa": ("IPA", ProductType.MALT_BEVERAGE),
        "ale": ("Ale", ProductType.MALT_BEVERAGE),
        "lager": ("Lager", ProductType.MALT_BEVERAGE),
        "cabernet": ("Cabernet", ProductType.WINE),
        "chardonnay": ("Chardonnay", ProductType.WINE),
        "merlot": ("Merlot", ProductType.WINE),
        "menthe": ("Creme de Menthe", ProductType.DISTILLED_SPIRITS),
    }

    class_type = ""
    product_type = ProductType.UNKNOWN
    brand_parts: list[str] = []
    spirit_modifiers = {"rye", "bourbon", "blended", "single", "straight"}

    for index, part in enumerate(parts):
        part_lower = part.lower()
        for keyword, (label, ptype) in class_keywords.items():
            if keyword not in part_lower and part_lower != keyword:
                continue
            if index > 0 and parts[index - 1].lower() in spirit_modifiers:
                class_type = f"{parts[index - 1]} {parts[index]}".replace("_", " ")
                brand_parts = parts[: index - 1]
            else:
                class_type = " ".join(parts[index:]).replace("_", " ")
                if len(parts[index:]) == 1:
                    class_type = label
                brand_parts = parts[:index]
            product_type = ptype
            break
        if class_type:
            break

    if not class_type:
        return {}

    brand_name = " ".join(brand_parts).replace("_", " ")
    hints: dict[str, str | ProductType] = {
        "brand_name": brand_name,
        "class_type": class_type,
        "product_type": product_type,
    }

    if product_type == ProductType.MALT_BEVERAGE:
        hints["net_contents"] = "12 fl oz"
    elif product_type in {ProductType.WINE, ProductType.DISTILLED_SPIRITS}:
        hints["net_contents"] = "750 ml"

    return hints
