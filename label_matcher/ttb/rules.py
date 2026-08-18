from __future__ import annotations

from dataclasses import dataclass

from label_matcher.models import ProductType


@dataclass(frozen=True)
class FieldRule:
    key: str
    label: str
    required_on_label: bool
    required_on_application: bool
    match_required: bool
    cfr_reference: str
    form_field: str = ""

    @property
    def required(self) -> bool:
        """Backward-compatible alias for label requirement."""
        return self.required_on_label

    @property
    def description(self) -> str:
        """Backward-compatible alias for CFR citation."""
        return self.cfr_reference


TTB_FIELD_RULES: dict[ProductType, list[FieldRule]] = {
    ProductType.WINE: [
        FieldRule(
            "brand_name",
            "Brand Name",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 4.39 — brand label",
            form_field="F 5100.31 §6",
        ),
        FieldRule(
            "class_type",
            "Class / Type",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 4.39 — class/type designation",
            form_field="F 5100.31 §9",
        ),
        FieldRule(
            "alcohol_content",
            "Alcohol Content",
            required_on_label=False,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 4.36 — mandatory over 14% ABV on label",
            form_field="F 5100.31 §13",
        ),
        FieldRule(
            "net_contents",
            "Net Contents",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 4.37 — net contents on label",
            form_field="F 5100.31 §12",
        ),
        FieldRule(
            "name_and_address",
            "Name & Address (State/Country)",
            required_on_label=True,
            required_on_application=True,
            match_required=False,
            cfr_reference="27 CFR 4.35 — bottler state or country on label",
            form_field="F 5100.31 §8",
        ),
        FieldRule(
            "sulfite_declaration",
            "Sulfite Declaration",
            required_on_label=False,
            required_on_application=False,
            match_required=True,
            cfr_reference='27 CFR 4.32(e) — "Contains sulfites" if ≥10 ppm',
            form_field="F 5100.31 (optional)",
        ),
        FieldRule(
            "country_of_origin",
            "Country of Origin",
            required_on_label=False,
            required_on_application=False,
            match_required=True,
            cfr_reference="27 CFR 4.35 — imports only",
            form_field="F 5100.31 (imports)",
        ),
        FieldRule(
            "health_warning",
            "Government Warning",
            required_on_label=True,
            required_on_application=False,
            match_required=False,
            cfr_reference="27 U.S.C. §214 — ABTA health warning on label",
            form_field="Label only",
        ),
    ],
    ProductType.MALT_BEVERAGE: [
        FieldRule(
            "brand_name",
            "Brand Name",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 7.64 — brand on label",
            form_field="F 5100.31 §6",
        ),
        FieldRule(
            "class_type",
            "Class / Type",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 7.65 — malt beverage designation",
            form_field="F 5100.31 §9",
        ),
        FieldRule(
            "net_contents",
            "Net Contents",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 7.70 — net contents",
            form_field="F 5100.31 §12",
        ),
        FieldRule(
            "name_and_address",
            "Name & Address (State/Country)",
            required_on_label=True,
            required_on_application=True,
            match_required=False,
            cfr_reference="27 CFR 7.66–7.68 — bottler state or country on label",
            form_field="F 5100.31 §8",
        ),
        FieldRule(
            "alcohol_content",
            "Alcohol Content",
            required_on_label=False,
            required_on_application=False,
            match_required=True,
            cfr_reference="27 CFR 7.71 — when alcohol from flavors/additives",
            form_field="F 5100.31 §13 (if applicable)",
        ),
        FieldRule(
            "country_of_origin",
            "Country of Origin",
            required_on_label=False,
            required_on_application=False,
            match_required=True,
            cfr_reference="27 CFR 7.69 — imports only",
            form_field="F 5100.31 (imports)",
        ),
        FieldRule(
            "health_warning",
            "Government Warning",
            required_on_label=True,
            required_on_application=False,
            match_required=False,
            cfr_reference="27 U.S.C. §214 — ABTA health warning on label",
            form_field="Label only",
        ),
    ],
    ProductType.DISTILLED_SPIRITS: [
        FieldRule(
            "brand_name",
            "Brand Name",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 5.64 — same field of vision as class & ABV",
            form_field="F 5100.31 §6",
        ),
        FieldRule(
            "class_type",
            "Class / Type",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 5.141 — standard of identity",
            form_field="F 5100.31 §9",
        ),
        FieldRule(
            "alcohol_content",
            "Alcohol Content",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 5.65 — mandatory ABV on label",
            form_field="F 5100.31 §13",
        ),
        FieldRule(
            "net_contents",
            "Net Contents",
            required_on_label=True,
            required_on_application=True,
            match_required=True,
            cfr_reference="27 CFR 5.47 — net contents",
            form_field="F 5100.31 §12",
        ),
        FieldRule(
            "name_and_address",
            "Name & Address (State/Country)",
            required_on_label=True,
            required_on_application=True,
            match_required=False,
            cfr_reference="27 CFR 5.36 — bottler state or country on label",
            form_field="F 5100.31 §8",
        ),
        FieldRule(
            "country_of_origin",
            "Country of Origin",
            required_on_label=False,
            required_on_application=False,
            match_required=True,
            cfr_reference="27 CFR 5.36 — imports only",
            form_field="F 5100.31 (imports)",
        ),
        FieldRule(
            "health_warning",
            "Government Warning",
            required_on_label=True,
            required_on_application=False,
            match_required=False,
            cfr_reference="27 U.S.C. §214 — ABTA health warning on label",
            form_field="Label only",
        ),
    ],
}

WINE_KEYWORDS = {
    "wine",
    "vintage",
    "vineyard",
    "cabernet",
    "merlot",
    "chardonnay",
    "pinot",
    "sauvignon",
    "riesling",
    "zinfandel",
    "malbec",
    "syrah",
    "shiraz",
    "bordeaux",
    "champagne",
    "sparkling",
    "port",
    "sherry",
    "sulfites",
    "appellation",
    "estate bottled",
    "nv",
}

MALT_KEYWORDS = {
    "beer",
    "ale",
    "lager",
    "ipa",
    "stout",
    "porter",
    "pilsner",
    "malt beverage",
    "malt liquor",
    "wheat beer",
    "hazy",
    "double ipa",
    "session",
    "brewed",
    "brewery",
    "hops",
}

SPIRITS_KEYWORDS = {
    "whiskey",
    "whisky",
    "bourbon",
    "rye",
    "scotch",
    "vodka",
    "gin",
    "rum",
    "tequila",
    "mezcal",
    "brandy",
    "cognac",
    "liqueur",
    "cordial",
    "distilled",
    "proof",
    "straight",
    "single malt",
    "blended",
    "neutral spirits",
}


def rules_for(product_type: ProductType) -> list[FieldRule]:
    return TTB_FIELD_RULES.get(product_type, TTB_FIELD_RULES[ProductType.WINE])


def field_required_on_application(rule: FieldRule, application) -> bool:
    """Whether this field is required on the TTB F 5100.31 application for this product."""
    if rule.key == "health_warning":
        return False
    if rule.key == "country_of_origin":
        return application.is_import
    if rule.key == "sulfite_declaration":
        return bool(application.sulfite_declaration)
    if rule.key == "alcohol_content" and application.product_type == ProductType.MALT_BEVERAGE:
        return bool(application.alcohol_content)
    if not rule.required_on_application:
        return False
    return True


def field_required_on_label(rule: FieldRule, application) -> bool:
    """Whether this field is required on label artwork per TTB regulations."""
    from label_matcher.ttb.extractors import normalize_alcohol

    if rule.key == "health_warning":
        return True
    if rule.key == "country_of_origin":
        return application.is_import
    if rule.key == "sulfite_declaration":
        return bool(application.sulfite_declaration)
    if rule.key == "alcohol_content":
        if application.product_type == ProductType.DISTILLED_SPIRITS:
            return True
        if application.product_type == ProductType.WINE:
            abv = normalize_alcohol(application.alcohol_content)
            if abv:
                try:
                    return float(abv) >= 14.0
                except ValueError:
                    return True
            return False
        return bool(application.alcohol_content)
    return rule.required_on_label
