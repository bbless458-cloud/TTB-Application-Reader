from __future__ import annotations

import re

from label_matcher.models import ComplianceIssue, LabelApplication, ProductType, TtbLabelFields
from label_matcher.ttb.extractors import (
    has_health_warning,
    jurisdiction_present_on_label,
    text_contains,
)
from label_matcher.ttb.rules import rules_for


def _has_health_warning(text: str) -> bool:
    return has_health_warning(text)


def check_ttb_compliance(
    label: TtbLabelFields,
    application: LabelApplication,
) -> list[ComplianceIssue]:
    issues: list[ComplianceIssue] = []
    product_type = application.product_type
    raw = label.raw_text or ""

    if not label.health_warning and not _has_health_warning(raw):
        issues.append(
            ComplianceIssue(
                rule_id="health_warning",
                severity="warning",
                message="Government health warning statement not detected on label artwork.",
                cfr_reference="27 CFR — required for beverages ≥0.5% ABV",
            )
        )

    if product_type == ProductType.DISTILLED_SPIRITS:
        from label_matcher.ttb.extractors import _extract_alcohol_statement

        abv_on_label = label.alcohol_content or bool(_extract_alcohol_statement(raw))
        if not abv_on_label:
            issues.append(
                ComplianceIssue(
                    rule_id="spirits_abv",
                    severity="warning",
                    message="Alcohol content (ABV) not detected on label — mandatory for distilled spirits.",
                    cfr_reference="27 CFR 5.65",
                )
            )

    if product_type == ProductType.DISTILLED_SPIRITS:
        brand_ok = label.brand_name or text_contains(raw, application.brand_name)
        class_ok = label.class_type or text_contains(raw, application.class_type)
        if not brand_ok or not class_ok:
            issues.append(
                ComplianceIssue(
                    rule_id="spirits_field_of_vision",
                    severity="warning",
                    message="Brand name, class/type, and ABV must appear on the label (same field of vision).",
                    cfr_reference="27 CFR 5.64 / 5.141",
                )
            )

    if application.sulfite_declaration and not label.sulfite_declaration:
        if not text_contains(raw, application.sulfite_declaration):
            issues.append(
                ComplianceIssue(
                    rule_id="sulfite_declaration",
                    severity="error",
                    message='Application declares sulfites but "Contains sulfites" not found on label.',
                    cfr_reference="27 CFR 4.32(e)",
                )
            )

    if application.is_import and application.country_of_origin and not label.country_of_origin:
        if not text_contains(raw, application.country_of_origin):
            issues.append(
                ComplianceIssue(
                    rule_id="country_of_origin",
                    severity="warning",
                    message="Import application lists country of origin but it was not detected on label.",
                    cfr_reference="CBP / 27 CFR 7.69 (malt) or import rules",
                )
            )

    for rule in rules_for(product_type):
        if not rule.required_on_label or rule.key == "health_warning":
            continue
        value = getattr(label, rule.key, None)
        if isinstance(value, bool):
            present = value
        else:
            present = bool(value and str(value).strip())

        if not present and rule.key == "name_and_address" and application.name_and_address:
            present = jurisdiction_present_on_label(
                raw,
                application.name_and_address,
                country_of_origin=application.country_of_origin,
                is_import=application.is_import,
            )

        if not present and rule.key == "brand_name":
            present = text_contains(raw, application.brand_name)

        if not present and rule.key == "class_type":
            present = text_contains(raw, application.class_type)

        if not present and rule.key == "net_contents":
            present = text_contains(raw, application.net_contents)

        if not present:
            issues.append(
                ComplianceIssue(
                    rule_id=f"missing_{rule.key}",
                    severity="warning",
                    message=f"TTB field not detected on label: {rule.label}.",
                    cfr_reference=rule.cfr_reference,
                )
            )

    return issues


def has_blocking_issues(issues: list[ComplianceIssue]) -> bool:
    return any(issue.severity == "error" for issue in issues)