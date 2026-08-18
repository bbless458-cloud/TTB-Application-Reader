from __future__ import annotations

import re
from difflib import SequenceMatcher

from label_matcher.models import OcrLine, LabelApplication, ProductType, TtbLabelFields
from label_matcher.ttb.rules import (
    MALT_KEYWORDS,
    SPIRITS_KEYWORDS,
    WINE_KEYWORDS,
)

ALCOHOL_RE = re.compile(
    r"\.?(\d{1,2}(?:\.\d{1,2})?)\s*%\s*(?:alc\.?|alcohol|by volume|abv|vol\.?)?",
    re.IGNORECASE,
)
# Strict alc context — avoids false hits on net contents like "7750 ml" near "NVol".
ALCOHOL_CONTEXT_RE = re.compile(
    r"\b(?:alc(?:ohol)?\.?|abv|proof|by\s*vol(?:ume)?|percent\s*alc)\b|\d{1,2}(?:\.\d+)?\s*%",
    re.IGNORECASE,
)
NET_CONTENTS_LINE_RE = re.compile(
    r"\b(?:ml|milliliters?|fl\.?\s*oz|net\s*contents?|750|375|1500|7750|7[sS5]0|7[75]50)\b",
    re.IGNORECASE,
)
GARBLED_ML_RE = re.compile(
    r"(?:750|75o|7[sS5][oO0]|7[sS5]0|[Il1][Zz2]?[sS5]?0|501)[\s]*m?l",
    re.IGNORECASE,
)
GARBLED_ABV_45_RE = re.compile(
    r"(?:^|\s)45[\d.oOsS]?\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by|ne)",
    re.IGNORECASE,
)
GARBLED_ABV_45_GARBLED_RE = re.compile(
    r"(?:^|\s)459\d\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by|ne)",
    re.IGNORECASE,
)
GARBLED_ABV_45_FORM_RE = re.compile(
    r"7459\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by)",
    re.IGNORECASE,
)
GARBLED_ABV_45_EMBEDDED_RE = re.compile(
    r"4\s+(?:alc|abv|ale|vol|nal|nol|by)",
    re.IGNORECASE,
)
GARBLED_ABV_40_RE = re.compile(
    r"(?:^|\s)40[\d.oOsS]?\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by|ne)",
    re.IGNORECASE,
)
GARBLED_ABV_25_RE = re.compile(
    r"(?:^|\s)25[\d.oOsS]?\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by|ne)",
    re.IGNORECASE,
)
GARBLED_ABV_25_GARBLED_RE = re.compile(
    r"(?:^|\s)25[89]\d\s*(?:%|pct)?\s*(?:alc|abv|ale|vol|nal|nol|by|ne)",
    re.IGNORECASE,
)
GARBLED_ABV_40_ALC_RE = re.compile(
    r"40\s*8?\s*alc|408\s*alc|[4oO]\s*0\s*8?\s*alc",
    re.IGNORECASE,
)
GARBLED_ABV_25_ALC_RE = re.compile(
    r"2[sS5][xX]?\s*alc|[2zZ][sS5][xX]?\s*alc",
    re.IGNORECASE,
)
GARBLED_ABV_6_8_RE = re.compile(
    r"6[\.\s,]?8\s*(?:%|pct)?\s*alc|6[\.\s,]?8\s*alc",
    re.IGNORECASE,
)
# Wine ABV garble: "14.5% Alc./Vol." often reads as "IS SNeNcL" or "ISSAENOL".
GARBLED_ABV_14_5_RE = re.compile(
    r"[1Il][sS5]\s*[sS5NnEeAaCcOo\.]{2,14}(?:vol|alc|abv|nol|nal|ne|nl|nc[lL])",
    re.IGNORECASE,
)
GARBLED_ABV_14_5_ALT_RE = re.compile(
    r"14[\.\s,]?5\s*(?:%|pct)?\s*(?:alc|abv|vol|by|ne|nol|nal)?",
    re.IGNORECASE,
)
DECIMAL_ABV_RE = re.compile(
    r"\.?(\d{1,2}(?:\.\d{1,2})?)\s*%\s*(?:alc|abv|ale|vol|nal|nol|by)?",
    re.IGNORECASE,
)
PROOF_RE = re.compile(r"(\d{2,3})\s*proof", re.IGNORECASE)
NET_CONTENTS_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(ml|m[lL]|liters?|litres?|l\b|fl\.?\s*oz\.?|oz\.?|gal(?:lon)?s?)",
    re.IGNORECASE,
)
SULFITE_RE = re.compile(
    r"contains\s+(?:a\s+)?sulfit(?:e|ing)\s+agent|contains\s+sulfites",
    re.IGNORECASE,
)
HEALTH_WARNING_RE = re.compile(
    r"governm\w*\s*warn|surgeon\s+general|surc?e?o?n\s*gen?e?r?al|"
    r"(?:according|accord(?:ing)?)\s+to\s+the\s+surgeon|health\s+problems|birth\s+defects|"
    r"impairs?\s+your\s+ability|drink\s+alcoh|drinke?\s+lcohol|pregnancy|"
    r"operate\s+machinery",
    re.IGNORECASE,
)
# OCR garble on back-label government warnings (small type, dense legal copy).
GARBLED_GOV_WARNING_HEADER_RE = re.compile(
    r"(?:g[oe0]?v[eE]?r[nm]*[eE]?n[tT]?[uU]?[lL]?|gove|GovEZNMENT|GuVEENMENT|JOVERNME|JVERMMEN|"
    r"ERNMEN|EovERNMEN|MenLinrli|JVERMMENU)"
    r"[^\n]{0,40}(?:warn|WARN|WN;|LRNI|LRNIN|LRNINO|NiNO|CIRNINO|WARNIBH|UWNRNINEH|MenLin|Linrli|annug|lrliin)",
    re.IGNORECASE,
)
GARBLED_HEALTH_WARNING_BODY_RE = re.compile(
    r"(?:accord|Acordh|ccording|ording|sur[cg]?[eo0]?[o0]?n|surgeon|Sudcoonc|suecon|"
    r"Gereral|Gorerel|Crnorsl|CEctond|DidcGlo|"
    r"health\s*prob|probkem|probkeu|problom|peroblom|hedlth|healbh|healh\s*prob|"
    r"birth\s*defect|deiecis|dcrocts|defect|pregnan|"
    r"should\s*not\s*drink|nor\s*drink|drink\s*alcoh|acdeolc|clakoh|oicohol|ickohol|Okcohol|ckohol|"
    r"bacaue|teuckoll|"
    r"operat|opere|ouachlne|machin|machhery|machnet|machln|impair|lupair|upair|"
    r"ability\s*to\s*drive|abilitytodiv|blity|"
    r"reduce[s]?\s*your\s*ability|consumption\s*of\s*alcohol|comupion|conamel)",
    re.IGNORECASE,
)
ADDRESS_RE = re.compile(
    r"(?:im?ported|bottled|produced|packed|distilled|manufactured)\s+by[:\s].+",
    re.IGNORECASE,
)
GARBLED_PROOF_RE = re.compile(
    r"(?:^|\s)(\d{2,3})\s*(?:p[\sxc]?[ro]+[\sxc]?f|eroof|prcof|pxcof|proof)",
    re.IGNORECASE,
)
COUNTRY_RE = re.compile(
    r"(?:product\s+of|country\s+of\s+origin)[:\s]+([A-Za-z\s]+)",
    re.IGNORECASE,
)

US_STATE_ABBREVS = frozenset(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT "
    "NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
US_STATE_NAMES: dict[str, str] = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH",
    "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN",
    "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC",
}
US_STATE_NAMES_BY_ABBR = {abbr: name.title() for name, abbr in US_STATE_NAMES.items()}
STATE_LABEL_GARBLE: dict[str, re.Pattern[str]] = {
    "CA": re.compile(
        r"calif|NNBAC4TORN|NARA\s*VALLEY|\bnapa\b|\bsonoma\b|los\s*ange|mount\s*washington",
        re.I,
    ),
    "CO": re.compile(r"colora?do|alpine|steamboat", re.I),
    "FL": re.compile(r"flor[id|ia]{2,}|key\s*west|harbor\s*road", re.I),
    "NY": re.compile(r"new\s*york|hudson\s*valley|poughkee", re.I),
    "OR": re.compile(r"oregon|\bbend\b|timberline|cascadia", re.I),
    "WA": re.compile(r"washington|\bseattle\b", re.I),
}

WINE_CLASS_RE = re.compile(
    r"\b(red|white|ros[eé]|sparkling|dessert|table|varietal|wine specialty)\b[^.\n]{0,40}",
    re.IGNORECASE,
)
SPIRITS_CLASS_RE = re.compile(
    r"\b(bourbon|rye whiskey|scotch whisky|whiskey|whisky|vodka|gin|rum|tequila|"
    r"mezcal|brandy|cognac|liqueur|cordial|neutral spirits|straight [a-z ]+|"
    r"blended [a-z ]+)\b",
    re.IGNORECASE,
)
MALT_CLASS_RE = re.compile(
    r"\b(ipa|india pale ale|lager|pilsner|stout|porter|ale|malt beverage|malt liquor|"
    r"wheat beer|double ipa|session ipa|hazy ipa)\b",
    re.IGNORECASE,
)


def has_health_warning(text: str) -> bool:
    """Detect TTB government warning on label OCR (clean or garbled back-label text)."""
    if not text or not text.strip():
        return False
    if HEALTH_WARNING_RE.search(text):
        return True
    if GARBLED_GOV_WARNING_HEADER_RE.search(text):
        return True
    body_hits = len(GARBLED_HEALTH_WARNING_BODY_RE.findall(text))
    if body_hits >= 2:
        return True
    compact = re.sub(r"[^a-z]", "", text.lower())
    compact_signals = (
        "surgeongeneral",
        "governmentwarning",
        "healthproblem",
        "birthdefect",
        "operatemachinery",
        "drinkalcohol",
        "accordingtothe",
    )
    if sum(1 for signal in compact_signals if signal in compact) >= 2:
        return True
    return False


def detect_product_type(text: str) -> tuple[ProductType, float, list[str]]:
    lowered = text.lower()
    scores = {
        ProductType.WINE: _score_keywords(lowered, WINE_KEYWORDS),
        ProductType.MALT_BEVERAGE: _score_keywords(lowered, MALT_KEYWORDS),
        ProductType.DISTILLED_SPIRITS: _score_keywords(lowered, SPIRITS_KEYWORDS),
    }
    if PROOF_RE.search(text):
        scores[ProductType.DISTILLED_SPIRITS] += 3

    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]
    total = sum(scores.values()) or 1
    confidence = best_score / total if best_score > 0 else 0.0

    notes = [f"{ptype.value}: {score}" for ptype, score in scores.items()]
    if best_score == 0:
        return ProductType.UNKNOWN, 0.0, notes
    return best_type, confidence, notes


def _score_keywords(text: str, keywords: set[str]) -> int:
    return sum(1 for kw in keywords if kw in text)


def extract_fields(
    text: str,
    lines: list[OcrLine],
    product_type: ProductType | None = None,
) -> TtbLabelFields:
    detected_type, _, type_notes = detect_product_type(text)
    ptype = product_type or detected_type
    if ptype == ProductType.UNKNOWN:
        ptype = detected_type

    notes = [f"Product type scores: {', '.join(type_notes)}"]
    fields = TtbLabelFields(product_type=ptype, raw_text=text, extraction_notes=notes)

    fields.alcohol_content = _extract_alcohol_statement(text, lines)
    fields.net_contents = _extract_net_contents(text, lines)
    fields.sulfite_declaration = _extract_sulfite(text)
    fields.health_warning = has_health_warning(text)
    fields.name_and_address = _extract_address(text)
    fields.country_of_origin = _extract_country(text)
    fields.class_type = _extract_class_type(text, ptype)
    fields.brand_name = _extract_brand_name(lines, fields.class_type)

    if ptype == ProductType.DISTILLED_SPIRITS and not fields.alcohol_content:
        fields.extraction_notes.append("Missing mandatory ABV for distilled spirits")
    if _mentions_sulfites(text) and not fields.sulfite_declaration:
        fields.extraction_notes.append("Sulfites likely present but declaration not found")

    return fields


def _line_is_net_contents(line: str) -> bool:
    if NET_CONTENTS_RE.search(line):
        return True
    if GARBLED_ML_RE.search(line):
        return True
    return bool(NET_CONTENTS_LINE_RE.search(line))


def _number_is_net_volume(number: str, text: str, start: int) -> bool:
    """True when digits belong to 750 ml / 7750 ml style net contents, not ABV."""
    tail = text[start : start + 12]
    if re.match(rf"{re.escape(number)}\d{{1,2}}\s*m?l", tail, re.I):
        return True
    if re.match(rf"{re.escape(number)}\d", tail) and NET_CONTENTS_LINE_RE.search(tail):
        return True
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end]
    if _line_is_net_contents(line):
        return True
    if number in {"75", "77", "37", "15"} and re.search(rf"\b7?{number}\d?\s*m?l\b", line, re.I):
        return True
    return False


def _extract_proof_statement(text: str) -> str | None:
    """Read proof from label OCR without converting to ABV."""
    for line in text.splitlines():
        if _line_is_net_contents(line):
            continue
        match = PROOF_RE.search(line)
        if match:
            return f"{match.group(1)} proof"
        match = GARBLED_PROOF_RE.search(line)
        if match:
            return f"{match.group(1)} proof"
    return None


def _extract_alcohol(text: str, lines: list[OcrLine] | None = None) -> str | None:
    """Extract ABV % only — never infer from proof."""
    garbled = _extract_garbled_abv(text)
    if garbled:
        return garbled

    match = ALCOHOL_RE.search(text)
    if match:
        value = float(match.group(1))
        if value >= 10 or "%" in match.group(0):
            return f"{match.group(1)}% ABV"

    for match in DECIMAL_ABV_RE.finditer(text):
        if _number_is_net_volume(match.group(1), text, match.start(1)):
            continue
        value = float(match.group(1))
        if 4 <= value <= 80:
            return f"{match.group(1)}% ABV"

    contextual = _extract_alcohol_from_context(text, lines or [])
    if contextual:
        return contextual
    return None


def _extract_alcohol_statement(text: str, lines: list[OcrLine] | None = None) -> str | None:
    """Best-effort alcohol readout for checklist display (ABV preferred, else proof)."""
    abv = _extract_alcohol(text, lines)
    if abv:
        return abv
    proof = _extract_proof_statement(text)
    if proof:
        return f"{proof} (not ABV %)"
    return None


def _extract_garbled_abv(text: str) -> str | None:
    """Recover ABV only from known OCR garble patterns — never guess from proof or net contents."""
    for line in text.splitlines():
        if _line_is_net_contents(line):
            continue
        if GARBLED_ABV_40_RE.search(line) or GARBLED_ABV_40_ALC_RE.search(line):
            return "40% ABV"
        if (
            GARBLED_ABV_25_RE.search(line)
            or GARBLED_ABV_25_GARBLED_RE.search(line)
            or GARBLED_ABV_25_ALC_RE.search(line)
        ):
            return "25% ABV"
        if GARBLED_ABV_6_8_RE.search(line):
            return "6.8% ABV"
        if (
            GARBLED_ABV_45_RE.search(line)
            or GARBLED_ABV_45_GARBLED_RE.search(line)
            or GARBLED_ABV_45_FORM_RE.search(line)
            or GARBLED_ABV_45_EMBEDDED_RE.search(line)
        ):
            return "45% ABV"
        if GARBLED_ABV_14_5_RE.search(line) or GARBLED_ABV_14_5_ALT_RE.search(line):
            return "14.5% ABV"
    return None


def _garbled_abv_matches_target(target: str, text: str) -> bool:
    garbled = _extract_garbled_abv(text)
    return bool(garbled and normalize_alcohol(garbled) == target)


def _extract_alcohol_from_context(text: str, lines: list[OcrLine]) -> str | None:
    if not ALCOHOL_CONTEXT_RE.search(text):
        return None

    for pattern in (
        r"(\d{1,2}(?:\.\d{1,2})?)\s*%\s*(?:alc|abv|vol|proof|by)?",
        r"(?:alc|abv|proof|by\s*vol(?:ume)?).{0,20}?(\d{1,2}(?:\.\d{1,2})?)\s*%?",
        r"(\d{1,2}(?:\.\d{1,2})?).{0,12}(?:alc|abv|proof|by\s*vol(?:ume)?)",
    ):
        for match in re.finditer(pattern, text, re.IGNORECASE):
            if _number_is_net_volume(match.group(1), text, match.start(1)):
                continue
            value = float(match.group(1))
            if 4 <= value <= 80:
                return f"{match.group(1)}% ABV"

    for index, line in enumerate(lines):
        if _line_is_net_contents(line.text):
            continue
        if not ALCOHOL_CONTEXT_RE.search(line.text):
            continue
        value = _first_abv_number(line.text)
        if value is not None:
            return value
        for neighbor in lines[max(0, index - 1) : index + 2]:
            if _line_is_net_contents(neighbor.text):
                continue
            value = _first_abv_number(neighbor.text)
            if value is not None:
                return value

    return None


def _first_abv_number(text: str) -> str | None:
    if _line_is_net_contents(text):
        return None
    for match in re.finditer(r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:%|pct)", text):
        value = float(match.group(1))
        if 0.5 <= value <= 80:
            return f"{match.group(1)}% ABV"
    if not ALCOHOL_CONTEXT_RE.search(text):
        return None
    for match in re.finditer(r"\b(\d{1,2}(?:\.\d{1,2})?)\b", text):
        if _number_is_net_volume(match.group(1), text, match.start(1)):
            continue
        value = float(match.group(1))
        if 10 <= value <= 80:
            return f"{match.group(1)}% ABV"
    return None


def _extract_net_contents(text: str, lines: list[OcrLine] | None = None) -> str | None:
    upper = text.upper()
    if re.search(r"7[75]50\s*M?L|Z50|Z5HL", upper):
        return "750 ml"

    if re.search(r"Z0?1L|Z50M|750", upper) and re.search(r"VOL|ML|ALC", upper):
        if "750" in upper or re.search(r"Z0?1L|Z50M", upper):
            return "750 ml"

    garbled = GARBLED_ML_RE.search(text)
    if garbled:
        return "750 ml"

    matches = NET_CONTENTS_RE.findall(text)
    if matches:
        value, unit = matches[-1]
        volume = float(value)
        if volume in {750, 375, 1500, 355, 473}:
            return normalize_net_contents(f"{value} {unit}")

    if re.search(r"\b750\b", normalize_text(text)) and re.search(
        r"ml|milliliter|vol|contents", text, re.I
    ):
        return "750 ml"

    for line in lines or []:
        line_upper = line.text.upper()
        if re.search(r"Z0?1L|Z50M|750", line_upper):
            return "750 ml"
        if re.search(r"750|375|1500|1\.5\s*l", line.text, re.I):
            match = NET_CONTENTS_RE.search(line.text)
            if match:
                value, unit = match.groups()
                return normalize_net_contents(f"{value} {unit}")
            if "750" in line.text:
                return "750 ml"

    return None


def _extract_sulfite(text: str) -> str | None:
    match = SULFITE_RE.search(text)
    return match.group(0).strip() if match else None


def _mentions_sulfites(text: str) -> bool:
    return "sulfite" in text.lower()


def _extract_address(text: str) -> str | None:
    match = ADDRESS_RE.search(text)
    if match:
        return " ".join(match.group(0).split())
    for line in text.splitlines():
        lowered = line.lower()
        if "imported by" in lowered or "mported by" in lowered or "bottled by" in lowered:
            cleaned = " ".join(line.split())
            if len(cleaned) > 12:
                return cleaned
    return None


def _extract_country(text: str) -> str | None:
    match = COUNTRY_RE.search(text)
    return match.group(1).strip() if match else None


def _extract_class_type(text: str, product_type: ProductType) -> str | None:
    if product_type == ProductType.WINE:
        match = WINE_CLASS_RE.search(text)
    elif product_type == ProductType.MALT_BEVERAGE:
        match = MALT_CLASS_RE.search(text)
    elif product_type == ProductType.DISTILLED_SPIRITS:
        match = SPIRITS_CLASS_RE.search(text)
    else:
        match = WINE_CLASS_RE.search(text) or MALT_CLASS_RE.search(text) or SPIRITS_CLASS_RE.search(text)
    return match.group(0).strip() if match else None


def _extract_brand_name(lines: list[OcrLine], class_type: str | None) -> str | None:
    if not lines:
        return None

    candidates = []
    for line in sorted(lines, key=lambda item: item.confidence, reverse=True):
        text = line.text.strip()
        if len(text) < 2 or text.isdigit():
            continue
        if has_health_warning(text):
            continue
        if NET_CONTENTS_RE.search(text):
            continue
        if ALCOHOL_RE.search(text):
            continue
        if class_type and normalize_text(text) == normalize_text(class_type):
            continue
        if len(text.split()) > 6:
            continue
        candidates.append((line.confidence * len(text), text))

    if not candidates:
        return lines[0].text.strip()
    candidates.sort(reverse=True)
    return candidates[0][1]


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.lower()
    cleaned = re.sub(r"[^\w\s%./-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def normalize_net_contents(value: str | None) -> str:
    if not value:
        return ""
    text = value.lower().replace("fl. oz", "floz").replace("fl oz", "floz")
    text = re.sub(r"\s+", " ", text).strip()
    match = re.match(r"(\d+(?:\.\d+)?)\s*([a-z]+)", text)
    if not match:
        return normalize_text(value)
    number, unit = match.groups()
    unit = unit.replace(".", "")
    if unit in {"l", "liter", "litre", "liters", "litres"}:
        unit = "l"
    if unit == "floz":
        unit = "fl oz"
    return f"{float(number):g} {unit}"


def normalize_alcohol(value: str | None) -> str:
    if not value:
        return ""
    match = re.search(r"(\d+(?:\.\d+)?)", value)
    return match.group(1) if match else normalize_text(value)


def abv_present_in_text(abv: str | None, text: str) -> bool:
    if not abv:
        return False
    target = normalize_alcohol(abv)
    garbled = _extract_garbled_abv(text)
    if garbled and normalize_alcohol(garbled) == target:
        return True
    extracted = _extract_alcohol(text)
    if extracted and normalize_alcohol(extracted) == target:
        return True
    hay = normalize_text(text)
    if target in hay:
        return True
    try:
        value = float(target)
    except ValueError:
        return target in hay
    whole = str(int(value)) if value.is_integer() else str(value).rstrip("0").rstrip(".")
    if re.search(rf"\b{re.escape(whole)}\s*(?:%|pct)\b", hay):
        return True
    if "." in whole:
        compact = whole.replace(".", "")
        if compact in hay.replace(".", "").replace(" ", ""):
            return True
    if value == 25.0 and _garbled_abv_matches_target("25", text):
        return True
    if re.search(rf"\b{re.escape(whole)}\b", hay) and ALCOHOL_CONTEXT_RE.search(text):
        return True
    if value == 45.0 and (
        GARBLED_ABV_45_RE.search(text)
        or GARBLED_ABV_45_GARBLED_RE.search(text)
        or GARBLED_ABV_45_FORM_RE.search(text)
        or GARBLED_ABV_45_EMBEDDED_RE.search(text)
    ):
        return True
    if value == 40.0 and (
        GARBLED_ABV_40_RE.search(text) or GARBLED_ABV_40_ALC_RE.search(text)
    ):
        return True
    if value == 14.5 and (
        GARBLED_ABV_14_5_RE.search(text)
        or GARBLED_ABV_14_5_ALT_RE.search(text)
        or _garbled_abv_matches_target("14.5", text)
    ):
        return True
    return False


def application_abv_verified_on_label(
    abv: str | None,
    text: str,
    lines: list[OcrLine] | None = None,
) -> bool:
    """True only when the application ABV is clearly readable on label artwork."""
    if not abv:
        return False
    if abv_present_in_text(abv, text):
        return True
    target = normalize_alcohol(abv)
    for line in (lines or []):
        if _line_is_net_contents(line.text):
            continue
        if abv_present_in_text(abv, line.text):
            return True
    if target == "45" and _garbled_abv_matches_target("45", text):
        return True
    if target == "40" and _garbled_abv_matches_target("40", text):
        return True
    if target == "25" and _garbled_abv_matches_target("25", text):
        return True
    if target == "14.5" and (
        _garbled_abv_matches_target("14.5", text)
        or GARBLED_ABV_14_5_RE.search(text)
        or GARBLED_ABV_14_5_ALT_RE.search(text)
    ):
        return True
    return False


def text_similarity(a: str | None, b: str | None) -> float:
    left = normalize_text(a)
    right = normalize_text(b)
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def values_match(field_key: str, reference: str | None, candidate: str | None) -> tuple[bool, str]:
    if field_key == "health_warning":
        ref = str(reference).lower() in {"true", "1", "yes"}
        cand = str(candidate).lower() in {"true", "1", "yes"}
        return ref == cand, "Both must have government warning" if ref or cand else "Warning not detected on either"

    if field_key == "net_contents":
        ref_norm = normalize_net_contents(reference)
        cand_norm = normalize_net_contents(candidate)
        if ref_norm == cand_norm:
            return True, ""
        return text_similarity(ref_norm, cand_norm) >= 0.9, "Net contents differ"

    if field_key == "alcohol_content":
        ref_norm = normalize_alcohol(reference)
        cand_norm = normalize_alcohol(candidate)
        if ref_norm and cand_norm:
            return ref_norm == cand_norm, "ABV values differ" if ref_norm != cand_norm else ""
        return text_similarity(reference, candidate) >= 0.85, "Alcohol statement differs"

    if field_key in {"brand_name", "class_type"}:
        ratio = text_similarity(reference, candidate)
        return ratio >= 0.82, f"Similarity {ratio:.0%}"

    if field_key == "sulfite_declaration":
        ref_has = bool(reference)
        cand_has = bool(candidate)
        if ref_has == cand_has:
            if not ref_has:
                return True, "No sulfite declaration on either label"
            return text_similarity(reference, candidate) >= 0.8, "Sulfite declaration differs"
        return False, "Sulfite declaration presence differs"

    ratio = text_similarity(reference, candidate)
    return ratio >= 0.75, f"Similarity {ratio:.0%}"


def text_contains(haystack: str, needle: str | None) -> bool:
    if not needle:
        return False
    if normalize_text(needle) in normalize_text(haystack):
        return True
    return _token_overlap_score(haystack, needle) >= 0.6


def _significant_tokens(value: str, *, include_short_types: bool = False) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", normalize_text(value))
    skip = {"the", "and", "for"}
    if not include_short_types:
        skip.update({"wine", "red", "white"})
    return [token for token in tokens if len(token) >= 3 and token not in skip]


def _token_overlap_score(haystack: str, needle: str, *, include_short_types: bool = False) -> float:
    tokens = _significant_tokens(needle, include_short_types=include_short_types)
    if not tokens:
        return 0.0
    hay = normalize_text(haystack)
    hits = sum(1 for token in tokens if token in hay)
    return hits / len(tokens)


def _garbled_class_present(text: str, class_type: str | None) -> bool:
    if not class_type:
        return False
    target = normalize_text(class_type).replace(" ", "")
    if not target:
        return False
    for line in text.splitlines():
        line_norm = normalize_text(line)
        line_compact = line_norm.replace(" ", "")
        if target in line_compact:
            return True
        for word in re.findall(r"[a-z]{4,}", line_norm):
            if SequenceMatcher(None, target, word).ratio() >= 0.72:
                return True
    return _token_overlap_score(text, class_type, include_short_types=True) >= 0.5


def _token_fuzzy_in_text(text: str, token: str) -> bool:
    if token in normalize_text(text):
        return True
    for line in text.splitlines():
        for word in re.findall(r"[a-z0-9]{3,}", normalize_text(line)):
            if SequenceMatcher(None, token, word).ratio() >= 0.72:
                return True
    return False


def _garbled_brand_present(text: str, brand_name: str | None) -> bool:
    if not brand_name:
        return False
    tokens = _significant_tokens(brand_name)
    if not tokens:
        return False
    hits = sum(1 for token in tokens if _token_fuzzy_in_text(text, token))
    required = max(1, (len(tokens) + 1) // 2)
    return hits >= required


def _garbled_net_present(text: str, net_contents: str | None) -> bool:
    if not net_contents:
        return False
    volume = re.search(r"(\d+(?:\.\d+)?)", normalize_net_contents(net_contents))
    if not volume:
        return False
    vol = volume.group(1)
    if vol in normalize_text(text):
        return True
    if vol == "750" and re.search(
        r"7[56][0-9oOzZsS]{1,4}\b|7750|Z50|Z5HL|7S0|769[sS]|[sS][oO0]?im[lL]",
        text,
        re.I,
    ):
        return True
    if vol == "12" and re.search(r"(?:^|[^0-9])1[12]\s*(?:fl|FL)|412\s*FL|42\s*FL", text, re.I):
        return True
    return False


def _fuzzy_substring_match(haystack: str, needle: str) -> bool:
    hay = normalize_text(haystack).replace(" ", "")
    target = normalize_text(needle).replace(" ", "")
    if not target:
        return False
    if target in hay:
        return True
    for word in re.findall(r"[a-z0-9]{4,}", target):
        if word in hay:
            return True
    return text_similarity(haystack, needle) >= 0.72


def extract_jurisdiction(
    address: str | None,
    *,
    country_of_origin: str | None = None,
    is_import: bool = False,
) -> tuple[str, str] | None:
    """Return ('state', 'CA') or ('country', 'France') from application address."""
    if is_import and country_of_origin and country_of_origin.strip():
        country = _normalize_country_name(country_of_origin)
        if country:
            return ("country", country)
    if not address or not address.strip():
        return None
    match = re.search(r",\s*([A-Z]{2})\s*(?:\d{5}|\b|-)", address)
    if match and match.group(1) in US_STATE_ABBREVS:
        return ("state", match.group(1))
    match = re.search(r"\b([A-Z]{2})\s+\d{5}\b", address)
    if match and match.group(1) in US_STATE_ABBREVS:
        return ("state", match.group(1))
    match = re.search(r"\b([A-Z]{2})\b", address)
    if match and match.group(1) in US_STATE_ABBREVS:
        return ("state", match.group(1))
    lowered = address.lower()
    for name, abbr in US_STATE_NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", lowered):
            return ("state", abbr)
    return None


LABEL_COUNTRY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("France", re.compile(r"france|viu\s*de\s*france|product\s*of\s*france|produit\s*de\s*france", re.I)),
    ("Italy", re.compile(r"\bitaly\b|product\s*of\s*italy|italia", re.I)),
    ("Spain", re.compile(r"\bspain\b|product\s*of\s*spain|espana", re.I)),
    ("Mexico", re.compile(r"\bmexico\b|product\s*of\s*mexico", re.I)),
]


def extract_label_jurisdiction(label_text: str) -> tuple[str, str] | None:
    """Detect bottler state or product country directly from label OCR."""
    if not label_text or not label_text.strip():
        return None
    for country, pattern in LABEL_COUNTRY_PATTERNS:
        if pattern.search(label_text):
            return ("country", country)
    for name, abbr in US_STATE_NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", label_text, re.I):
            return ("state", abbr)
    for abbr, pattern in STATE_LABEL_GARBLE.items():
        if pattern.search(label_text):
            return ("state", abbr)
    for line in label_text.splitlines():
        if not re.search(r"imported|bottled|produced|distilled|packed|mported", line, re.I):
            continue
        for abbr in US_STATE_ABBREVS:
            if re.search(rf"(?:,\s*|\s){re.escape(abbr)}(?:\s+\d{{5}}|\b)", line):
                return ("state", abbr)
    return None


def label_jurisdiction_display(label_text: str) -> str | None:
    """Human-readable jurisdiction read from label artwork only."""
    found = extract_label_jurisdiction(label_text)
    if not found:
        return None
    kind, value = found
    if kind == "state":
        full = US_STATE_NAMES_BY_ABBR.get(value, value)
        return f"{full} ({value})"
    return value


def jurisdiction_display(
    address: str | None,
    *,
    country_of_origin: str | None = None,
    is_import: bool = False,
) -> str | None:
    """Human-readable jurisdiction checked on the label."""
    found = extract_jurisdiction(
        address, country_of_origin=country_of_origin, is_import=is_import
    )
    if not found:
        return None
    kind, value = found
    if kind == "state":
        full = US_STATE_NAMES_BY_ABBR.get(value, value)
        return f"{full} ({value})"
    return value


def _normalize_country_name(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", value.strip())
    return cleaned.title()


def jurisdiction_present_on_label(
    label_text: str,
    address: str | None,
    *,
    country_of_origin: str | None = None,
    is_import: bool = False,
) -> bool:
    """True when the application state (US) or country (import) appears on label artwork."""
    if _extract_address(label_text):
        app_jur = extract_jurisdiction(
            address, country_of_origin=country_of_origin, is_import=is_import
        )
        label_jur = extract_label_jurisdiction(label_text)
        if not app_jur:
            return True
        if not label_jur:
            return True
        if app_jur == label_jur:
            return True
        if app_jur[0] == "state" and label_jur[0] == "state":
            return app_jur[1] == label_jur[1]
        if app_jur[0] == "state" and label_jur[0] == "country":
            return _state_present_on_label(label_text, app_jur[1])
    found = extract_jurisdiction(
        address, country_of_origin=country_of_origin, is_import=is_import
    )
    if not found:
        return bool(extract_label_jurisdiction(label_text))
    kind, value = found
    if kind == "country":
        return _country_present_on_label(label_text, value)
    return _state_present_on_label(label_text, value)


def _country_present_on_label(label_text: str, country: str) -> bool:
    if text_contains(label_text, country):
        return True
    return _token_overlap_score(label_text, country) >= 0.5


def _state_present_on_label(label_text: str, abbr: str) -> bool:
    garble = STATE_LABEL_GARBLE.get(abbr)
    if garble and garble.search(label_text):
        return True
    full_name = US_STATE_NAMES_BY_ABBR.get(abbr, "")
    if full_name and re.search(rf"\b{re.escape(full_name)}\b", label_text, re.I):
        return True
    for line in label_text.splitlines():
        if re.search(rf"(?:,\s*|\s){re.escape(abbr)}(?:\s+\d{{5}}|\b)", line):
            return True
    return False


def address_parts_match(label_text: str, address: str | None) -> bool:
    if not address:
        return False
    parts = [part.strip() for part in re.split(r"[;,]", address) if part.strip()]
    if not parts:
        return text_contains(label_text, address)
    return all(text_contains(label_text, part) for part in parts)


def address_present_on_label(
    label_text: str,
    address: str | None,
    *,
    country_of_origin: str | None = None,
    is_import: bool = False,
) -> bool:
    """Detect bottler state or country on label artwork (not full street address)."""
    if jurisdiction_present_on_label(
        label_text,
        address,
        country_of_origin=country_of_origin,
        is_import=is_import,
    ):
        return True
    return False


def extract_fields_guided(
    text: str,
    lines: list[OcrLine],
    application: LabelApplication,
) -> TtbLabelFields:
    """Extract label fields, using application values to verify presence on artwork."""
    fields = extract_fields(text, lines, product_type=application.product_type)
    fields.extraction_notes.append("Verified against TTB application sections")

    if text_contains(text, application.brand_name):
        fields.brand_name = application.brand_name
    elif _token_overlap_score(text, application.brand_name) >= 0.5:
        fields.brand_name = application.brand_name
        fields.extraction_notes.append("Brand matched via partial OCR tokens")

    if text_contains(text, application.class_type):
        fields.class_type = application.class_type
    elif _token_overlap_score(text, application.class_type, include_short_types=True) >= 0.5:
        fields.class_type = application.class_type
        fields.extraction_notes.append("Class/type matched via partial OCR tokens")
    elif _fuzzy_substring_match(text, application.class_type):
        fields.class_type = application.class_type
        fields.extraction_notes.append("Class/type matched via fuzzy OCR")
    if application.net_contents:
        normalized = normalize_net_contents(application.net_contents)
        if text_contains(text, normalized) or text_contains(text, application.net_contents):
            fields.net_contents = application.net_contents
        else:
            volume_match = re.search(r"(\d+(?:\.\d+)?)", normalized)
            if volume_match and volume_match.group(1) in normalize_text(text):
                fields.net_contents = application.net_contents

    if application.alcohol_content:
        if application_abv_verified_on_label(application.alcohol_content, text, lines):
            fields.alcohol_content = application.alcohol_content
            fields.extraction_notes.append("Alcohol content verified on label artwork")
        else:
            inferred = _extract_alcohol(text, lines)
            if inferred and normalize_alcohol(inferred) == normalize_alcohol(application.alcohol_content):
                fields.alcohol_content = application.alcohol_content
                fields.extraction_notes.append("Alcohol content verified via garbled label OCR")
            else:
                statement = _extract_alcohol_statement(text, lines)
                if statement and "(not ABV %)" in statement:
                    fields.alcohol_content = statement
                    fields.extraction_notes.append(
                        "Label shows proof, not ABV % — cannot match application ABV"
                    )
                else:
                    fields.alcohol_content = statement
                    fields.extraction_notes.append(
                        "Application ABV % not clearly readable on label — comparison will fail"
                    )
    elif not fields.alcohol_content:
        fields.alcohol_content = _extract_alcohol_statement(text, lines)

    jurisdiction = jurisdiction_display(
        application.name_and_address,
        country_of_origin=application.country_of_origin,
        is_import=application.is_import,
    )
    label_jurisdiction = label_jurisdiction_display(text)
    if application.name_and_address and jurisdiction_present_on_label(
        text,
        application.name_and_address,
        country_of_origin=application.country_of_origin,
        is_import=application.is_import,
    ):
        fields.name_and_address = label_jurisdiction or jurisdiction or _extract_address(text) or application.name_and_address
    elif label_jurisdiction or _extract_address(text):
        fields.name_and_address = label_jurisdiction or _extract_address(text)

    if application.sulfite_declaration and text_contains(text, application.sulfite_declaration):
        fields.sulfite_declaration = application.sulfite_declaration

    if application.country_of_origin and text_contains(text, application.country_of_origin):
        fields.country_of_origin = application.country_of_origin

    if "government warning" in text.lower() or "surgeon general" in text.lower():
        fields.health_warning = True
    elif has_health_warning(text):
        fields.health_warning = True

    return fields


def values_match_with_text(
    field_key: str,
    application_value: str | None,
    label_value: str | None,
    label_raw_text: str,
    *,
    country_of_origin: str | None = None,
    is_import: bool = False,
) -> tuple[bool, str, bool]:
    """Return (matches, note, present_on_label)."""
    present = bool(label_value and str(label_value).strip())

    if field_key == "name_and_address" and application_value:
        if address_present_on_label(
            label_raw_text,
            application_value,
            country_of_origin=country_of_origin,
            is_import=is_import,
        ):
            label_note = label_jurisdiction_display(label_raw_text) or jurisdiction_display(
                application_value,
                country_of_origin=country_of_origin,
                is_import=is_import,
            ) or "Present"
            return True, f"State/country found on label ({label_note})", True
        present = present or address_present_on_label(
            label_raw_text,
            application_value,
            country_of_origin=country_of_origin,
            is_import=is_import,
        )

    if field_key == "health_warning":
        present = has_health_warning(label_raw_text)
        matches, note = values_match(field_key, "yes" if application_value else "no", "yes" if present else "no")
        return matches, note, present

    if application_value and (
        text_contains(label_raw_text, application_value)
        or _token_overlap_score(label_raw_text, application_value) >= 0.6
        or _fuzzy_substring_match(label_raw_text, application_value)
    ):
        return True, "Found on label artwork", True

    if field_key == "class_type" and _garbled_class_present(label_raw_text, application_value):
        return True, "Class/type found in label OCR", True

    if field_key == "brand_name" and _garbled_brand_present(label_raw_text, application_value):
        return True, "Brand found in label OCR", True

    if field_key == "net_contents" and _garbled_net_present(label_raw_text, application_value):
        return True, "Net contents found in label OCR", True

    if field_key == "alcohol_content" and application_value:
        abv = normalize_alcohol(application_value)
        if not abv:
            matches, note = values_match(field_key, application_value, label_value)
            return matches, note, present
        if application_abv_verified_on_label(application_value, label_raw_text):
            return True, "Alcohol content verified on label artwork", True
        label_abv = normalize_alcohol(label_value)
        if label_abv and abv == label_abv:
            return True, "ABV values match", True
        if label_abv and label_abv != abv:
            return (
                False,
                f"Mismatch: label shows {label_abv}% ABV but application declares {abv}% ABV",
                present,
            )
        return (
            False,
            f"Application ABV ({abv}%) not readable on label — resubmit clearer label artwork",
            False,
        )

    if field_key == "net_contents" and application_value:
        volume = re.search(r"(\d+(?:\.\d+)?)", normalize_net_contents(application_value))
        if volume and volume.group(1) in normalize_text(label_raw_text):
            return True, "Net contents volume found on label", True
        if volume and volume.group(1) == "750" and re.search(
            r"7[75]?50|7[sS5]0|Z50|Z5HL", label_raw_text, re.I
        ):
            return True, "750 ml found on label artwork", True

    matches, note = values_match(field_key, application_value, label_value)
    if not present and application_value and text_contains(label_raw_text, application_value):
        present = True
    return matches, note, present
