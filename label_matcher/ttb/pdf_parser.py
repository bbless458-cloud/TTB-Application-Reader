from __future__ import annotations

import re
from dataclasses import dataclass, field

from label_matcher.models import LabelApplication, ProductType

NET_CONTENTS_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(milliliters?|ml|liters?|l\b|fl\.?\s*oz\.?|oz\.?|gallons?)",
    re.IGNORECASE,
)
TTB_ID_RE = re.compile(r"TTB\s+ID\s*\n\s*(\d+)", re.IGNORECASE)
CLASS_TYPE_RE = re.compile(
    r"CLASS\s*/?\s*TYPE\s*DESCRIPTION\s*\n\s*(.+?)(?:\n\s*EXPIRATION|\n\s*AFFIX|\Z)",
    re.IGNORECASE | re.DOTALL,
)

FIELD_STOP_RE = re.compile(
    r"^\s*(?:\d+[a-z]?\.\s|\d+\.\s|PART\s+[IVX]+\b|FOR TTB USE ONLY)",
    re.IGNORECASE,
)


@dataclass
class ParsedTtbPdfApplication:
    application: LabelApplication
    raw_text: str
    parsed_sections: dict[str, str] = field(default_factory=dict)
    parse_notes: list[str] = field(default_factory=list)


def parse_ttb_pdf_text(
    text: str,
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Parse TTB F 5100.31 COLA PDF text extracted via pymupdf."""
    normalized = _normalize_pdf_text(text)
    sections = _extract_pdf_sections(normalized)
    notes: list[str] = []

    ttb_id = TTB_ID_RE.search(normalized)
    app_id = ttb_id.group(1) if ttb_id else application_id

    product_type = _detect_pdf_product_type(normalized, sections)
    if product_type == ProductType.UNKNOWN:
        product_type = _infer_product_type_from_class(sections.get("class_type", ""))

    brand_name = sections.get("brand_name", "").strip()
    class_type = sections.get("class_type", "").strip()
    net_contents = _normalize_net_contents(sections.get("net_contents", ""))

    return _build_parsed_application(
        sections=sections,
        normalized=normalized,
        application_id=app_id,
        source_name=source_name,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        notes=notes,
        ttb_id=ttb_id.group(1) if ttb_id else None,
        name_and_address=sections.get("name_and_address"),
        is_import=_is_import(normalized, sections),
        alcohol_content=sections.get("alcohol_content"),
        sulfite_declaration=sections.get("sulfite_declaration"),
        country_of_origin=sections.get("country_of_origin"),
        fanciful_name=sections.get("fanciful_name"),
        wine_appellation=sections.get("wine_appellation"),
        strict=True,
    )


def parse_ttb_pdf_text_lenient(
    text: str,
    *,
    application_id: str = "application",
    source_name: str = "",
) -> ParsedTtbPdfApplication:
    """Parse whatever TTB-relevant fields are available from PDF text."""
    normalized = _normalize_pdf_text(text)
    sections = _extract_pdf_sections(normalized)
    notes: list[str] = []

    ttb_id = TTB_ID_RE.search(normalized)
    app_id = ttb_id.group(1) if ttb_id else application_id

    product_type = _detect_pdf_product_type(normalized, sections)
    if product_type == ProductType.UNKNOWN:
        product_type = _infer_product_type_from_class(sections.get("class_type", ""))

    brand_name = sections.get("brand_name", "").strip()
    class_type = sections.get("class_type", "").strip()
    net_contents = _normalize_net_contents(sections.get("net_contents", ""))

    return _build_parsed_application(
        sections=sections,
        normalized=normalized,
        application_id=app_id,
        source_name=source_name,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        notes=notes,
        name_and_address=sections.get("name_and_address"),
        is_import=_is_import(normalized, sections),
        alcohol_content=sections.get("alcohol_content"),
        sulfite_declaration=sections.get("sulfite_declaration"),
        country_of_origin=sections.get("country_of_origin"),
        fanciful_name=sections.get("fanciful_name"),
        wine_appellation=sections.get("wine_appellation"),
        strict=False,
    )


def _build_parsed_application(
    *,
    sections: dict[str, str],
    normalized: str,
    application_id: str,
    source_name: str,
    product_type: ProductType,
    brand_name: str,
    class_type: str,
    net_contents: str,
    notes: list[str],
    name_and_address: str | None = None,
    is_import: bool = False,
    alcohol_content: str | None = None,
    sulfite_declaration: str | None = None,
    country_of_origin: str | None = None,
    fanciful_name: str | None = None,
    wine_appellation: str | None = None,
    ttb_id: str | None = None,
    strict: bool = True,
) -> ParsedTtbPdfApplication:
    missing = [
        key
        for key, value in {
            "brand_name": brand_name,
            "class_type": class_type,
            "net_contents": net_contents,
        }.items()
        if not value
    ]
    if strict and missing:
        raise ValueError(
            f"TTB PDF missing required sections: {', '.join(missing)}. "
            f"Parsed: {sections}"
        )

    if not _has_minimum_application_data(
        brand_name, class_type, net_contents, alcohol_content, product_type
    ):
        raise ValueError(
            f"Could not read enough application information from '{source_name or application_id}'. "
            f"Need at least one of brand, class/type, net contents, or alcohol content."
        )

    if product_type == ProductType.UNKNOWN:
        product_type = _infer_product_type_from_class(class_type or brand_name)

    if product_type == ProductType.UNKNOWN:
        raise ValueError(
            f"Could not determine product type from TTB PDF '{source_name or application_id}'."
        )

    app_id = ttb_id or application_id
    if fanciful_name:
        notes.append(f"Fanciful name: {fanciful_name}")
    if wine_appellation:
        notes.append(f"Wine appellation: {wine_appellation}")

    application = LabelApplication(
        application_id=app_id,
        product_type=product_type,
        brand_name=brand_name,
        class_type=class_type,
        net_contents=net_contents,
        alcohol_content=_format_alcohol(alcohol_content),
        name_and_address=name_and_address,
        sulfite_declaration=sulfite_declaration,
        country_of_origin=country_of_origin,
        is_import=is_import,
        image_file=source_name or None,
    )

    parsed_sections = {
        key: value
        for key, value in {
            "brand_name": brand_name,
            "class_type": class_type,
            "net_contents": net_contents,
            "alcohol_content": alcohol_content,
            "name_and_address": name_and_address,
            "sulfite_declaration": sulfite_declaration,
            "country_of_origin": country_of_origin,
        }.items()
        if value
    }

    return ParsedTtbPdfApplication(
        application=application,
        raw_text=normalized,
        parsed_sections=parsed_sections,
        parse_notes=notes,
    )


def _has_minimum_application_data(
    brand_name: str,
    class_type: str,
    net_contents: str,
    alcohol_content: str | None,
    product_type: ProductType,
) -> bool:
    if any(value and str(value).strip() for value in (brand_name, class_type, net_contents, alcohol_content)):
        return True
    return product_type != ProductType.UNKNOWN


def _normalize_pdf_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}

    sections["brand_name"] = _field_after(text, r"6\.\s*BRAND\s*NAME")
    sections["fanciful_name"] = _field_after(text, r"7\.\s*FANCIFUL\s*NAME")
    sections["name_and_address"] = _extract_applicant_address(text)
    sections["net_contents"] = _extract_net_contents(text)
    sections["alcohol_content"] = _field_after(
        text,
        r"13\.\s*ALCOHOL\s*\n?\s*CONTENT",
        until=r"14\.\s*WINE|15\.\s*WINE|16\.\s*PHONE",
    )
    sections["wine_appellation"] = _field_after(
        text,
        r"14\.\s*WINE\s*\n?\s*APPELLATION\s*IF\s*ON\s*\n?\s*LABEL",
        until=r"15\.\s*WINE|16\.\s*PHONE|17\.\s*FAX",
    )

    class_match = CLASS_TYPE_RE.search(text)
    if class_match:
        sections["class_type"] = _clean_line(class_match.group(1))
    elif not sections.get("class_type"):
        grape = _field_after(text, r"10\.\s*GRAPE\s*\n?\s*VARIETAL")
        if grape:
            sections["class_type"] = grape

    if not sections.get("class_type") and sections.get("wine_appellation"):
        sections["class_type"] = sections["wine_appellation"]

    return {key: value for key, value in sections.items() if value}


def _field_after(
    text: str,
    start_pattern: str,
    *,
    until: str | None = None,
    multiline: bool = False,
) -> str:
    start = re.search(start_pattern, text, re.IGNORECASE)
    if not start:
        return ""

    remainder = text[start.end() :]
    if until:
        stop = re.search(until, remainder, re.IGNORECASE)
        if stop:
            remainder = remainder[: stop.start()]

    lines = [line.strip() for line in remainder.splitlines()]
    collected: list[str] = []
    for line in lines:
        if not line:
            if collected and not multiline:
                break
            continue
        if FIELD_STOP_RE.match(line):
            break
        if re.match(r"^\(Required\)$", line, re.I):
            continue
        if re.match(r"^\(If any\)$", line, re.I):
            continue
        collected.append(line)
        if not multiline:
            break

    if multiline:
        while collected and re.match(r"^\(Required\)$", collected[-1], re.I):
            collected.pop()
        return _clean_line("\n".join(collected[:4]))

    return _clean_line(collected[0] if collected else "")


def _extract_applicant_address(text: str) -> str:
    start = re.search(r"8\.\s*NAME\s*AND\s*ADDRESS\s*OF\s*APPLICANT", text, re.IGNORECASE)
    if not start:
        return ""

    remainder = text[start.end() :]
    stop = re.search(r"(?:8a\.|4\.\s*SERIAL\s*NUMBER|9\.\s*EMAIL\s*ADDRESS)", remainder, re.I)
    if stop:
        remainder = remainder[: stop.start()]

    lines = [line.strip() for line in remainder.splitlines() if line.strip()]
    collected: list[str] = []
    started = False
    for line in lines:
        if not started:
            if re.search(r"\(Required\)\s*$", line, re.I):
                continue
            if re.search(r"(?:REGISTRY|PERMIT|BREWER|INCLUDE|TRADENAME|SHOWN ON PLANT)", line, re.I):
                continue
            started = True
        if FIELD_STOP_RE.match(line):
            break
        collected.append(line)
        if len(collected) >= 4:
            break

    return _clean_line("\n".join(collected))


def _extract_net_contents(text: str) -> str:
    block = _field_after(
        text,
        r"12\.\s*NET\s*CONTENTS",
        until=r"13\.\s*ALCOHOL",
        multiline=True,
    )
    if not block:
        return ""

    matches = NET_CONTENTS_RE.findall(block)
    if not matches:
        return _clean_line(block)

    value, unit = matches[0]
    unit = unit.lower().rstrip(".")
    if unit.startswith("milliliter"):
        unit = "ml"
    elif unit.startswith("liter") or unit == "l":
        unit = "l"
    return f"{float(value):g} {unit}"


def _detect_pdf_product_type(text: str, sections: dict[str, str]) -> ProductType:
    if sections.get("wine_appellation") or re.search(r"14\.\s*WINE\s*\n?\s*APPELLATION", text, re.I):
        return ProductType.WINE

    class_type = sections.get("class_type", "")
    inferred = _infer_product_type_from_class(class_type)
    if inferred != ProductType.UNKNOWN:
        return inferred

    block = _field_after(text, r"5\.\s*TYPE\s*OF\s*PRODUCT", until=r"6\.\s*BRAND", multiline=True)
    lowered = block.lower()
    if "wine" in lowered and "distilled spirits" not in lowered[:20]:
        return ProductType.WINE

    return ProductType.UNKNOWN


def _infer_product_type_from_class(text: str) -> ProductType:
    lowered = text.lower()
    if any(k in lowered for k in ("whiskey", "whisky", "bourbon", "vodka", "gin", "rum", "tequila", "spirits", "brandy")):
        return ProductType.DISTILLED_SPIRITS
    if any(k in lowered for k in ("wine", "chardonnay", "cabernet", "sauvignon", "pinot", "riesling", "blanc", "merlot", "table red", "table white", "rosé", "rose")):
        return ProductType.WINE
    if any(k in lowered for k in ("beer", "lager", "ale", "ipa", "stout", "malt beverage", "malt liquor")):
        return ProductType.MALT_BEVERAGE
    return ProductType.UNKNOWN


def _is_import(text: str, sections: dict[str, str]) -> bool:
    block = _field_after(text, r"3\.\s*SOURCE\s*OF\s*\n?\s*PRODUCT", until=r"8\.\s*NAME", multiline=True)
    lowered = block.lower()
    has_import = "imported" in lowered
    has_domestic = "domestic" in lowered
    if has_import and not has_domestic:
        return True
    if has_domestic and not has_import:
        return False
    return False


def _format_alcohol(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = _clean_line(value)
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not match:
        return cleaned or None
    return f"{match.group(1)}% ABV"


def _normalize_net_contents(value: str) -> str:
    if not value:
        return ""
    match = NET_CONTENTS_RE.search(value)
    if not match:
        return _clean_line(value)
    number, unit = match.groups()
    unit = unit.lower().rstrip(".")
    if unit.startswith("milliliter"):
        unit = "ml"
    elif unit.startswith("liter") or unit == "l":
        unit = "l"
    return f"{float(number):g} {unit}"


def _clean_line(value: str) -> str:
    text = re.sub(r"\s+", " ", value.replace("\n", " ")).strip(" :;")
    return text
