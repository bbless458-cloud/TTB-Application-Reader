from __future__ import annotations

import time
from pathlib import Path

from label_matcher.models import (
    ApplicationReviewResult,
    FieldComparison,
    LabelApplication,
    OcrLine,
    ProductType,
    TtbLabelFields,
)
from label_matcher.ocr import ocr_stats, read_label_image
from label_matcher.ttb.compliance import check_ttb_compliance, has_blocking_issues
from label_matcher.ttb.extractors import (
    extract_fields_guided,
    has_health_warning,
    values_match_with_text,
    application_abv_verified_on_label,
    jurisdiction_display,
    jurisdiction_present_on_label,
    label_jurisdiction_display,
    text_contains,
    _extract_address,
    _extract_alcohol_statement,
)
from label_matcher.ttb.rules import field_required_on_application, field_required_on_label, rules_for
from label_matcher.ttb.label_extract import prepare_application_sources
from label_matcher.ttb.form_ocr_parser import parse_ttb_pdf_application


def review_ttb_application(application_path: Path | str) -> ApplicationReviewResult:
    """Full pipeline: parse TTB PDF application → extract label artwork → verify."""
    application_path = Path(application_path)
    started = time.perf_counter()

    try:
        sources = prepare_application_sources(application_path)
        parsed = parse_ttb_pdf_application(
            sources.form_text,
            application_id=application_path.stem,
            source_name=application_path.name,
            ocr_lines=sources.form_ocr_lines,
        )

        result = _review_parsed_application(
            parsed.application,
            sources.label_path,
            label_paths=sources.label_paths,
            parse_notes=parsed.parse_notes + sources.notes,
            fast_label_ocr=sources.fast_label_ocr,
            label_ocr_lines=sources.label_ocr_lines,
            label_ocr_text=sources.label_ocr_text,
        )
        result.processing_seconds = time.perf_counter() - started
        return result
    except Exception as exc:
        return ApplicationReviewResult(
            application_id=application_path.stem,
            image_path=str(application_path),
            approved=False,
            application_matches_label=False,
            ttb_compliant=False,
            confidence=0.0,
            summary=f"Review failed: {exc}",
            application=LabelApplication(
                application_id=application_path.stem,
                product_type=ProductType.UNKNOWN,
                brand_name="",
                class_type="",
                net_contents="",
            ),
            label_fields=TtbLabelFields(product_type=ProductType.UNKNOWN),
            field_comparisons=[],
            compliance_issues=[],
            processing_seconds=time.perf_counter() - started,
            error=str(exc),
        )


def _review_parsed_application(
    application: LabelApplication,
    image_path: Path,
    *,
    label_paths: list[Path] | None = None,
    parse_notes: list[str] | None = None,
    fast_label_ocr: bool = False,
    label_ocr_lines: list | None = None,
    label_ocr_text: str | None = None,
) -> ApplicationReviewResult:
    started = time.perf_counter()

    try:
        if label_ocr_lines is not None and label_ocr_text is not None:
            ocr_lines, ocr_text = label_ocr_lines, label_ocr_text
        else:
            ocr_lines, ocr_text = _ocr_label_artwork(
                image_path,
                label_paths=label_paths,
                product_type=application.product_type.value,
                fast=fast_label_ocr,
            )
        if _needs_label_ocr_retry(application, ocr_text, ocr_lines):
            ocr_lines, ocr_text = _ocr_label_artwork(
                image_path,
                label_paths=label_paths,
                product_type=application.product_type.value,
                fast=False,
                aggressive=False,
            )
        label_fields = extract_fields_guided(ocr_text, ocr_lines, application)
        label_fields.product_type = application.product_type
        label_fields.raw_text = ocr_text
        stats = ocr_stats(ocr_lines)

        comparisons = _compare_application_to_label(application, label_fields, ocr_text)
        compliance_issues = check_ttb_compliance(label_fields, application)

        required_checks = [
            c
            for c in comparisons
            if c.required_on_label or c.required_on_application
        ]
        app_match_checks = [
            c
            for c in comparisons
            if c.match_required and (c.present_on_application or c.required_on_application)
        ]
        app_match_failures = [c for c in app_match_checks if not c.matches]
        application_matches = len(app_match_failures) == 0
        ttb_compliant = not has_blocking_issues(compliance_issues) and all(
            c.matches for c in required_checks
        )
        approved = application_matches and all(c.matches for c in required_checks)

        confidence = _confidence_score(comparisons, compliance_issues, approved, stats)
        summary = _build_summary(
            approved, application_matches, ttb_compliant, app_match_failures, compliance_issues
        )
        notes = list(parse_notes or []) + list(label_fields.extraction_notes)
        notes.append(
            f"Label OCR: {stats['line_count']} lines, avg confidence {stats['avg_confidence']:.0%}"
        )

        fields_compared = len(required_checks)
        fields_matched = len([c for c in required_checks if c.matches])

        return ApplicationReviewResult(
            application_id=application.application_id,
            image_path=str(image_path),
            approved=approved,
            application_matches_label=application_matches,
            ttb_compliant=ttb_compliant,
            confidence=confidence,
            summary=summary,
            application=application,
            label_fields=label_fields,
            field_comparisons=comparisons,
            compliance_issues=compliance_issues,
            notes=notes,
            processing_seconds=time.perf_counter() - started,
            ocr_line_count=int(stats["line_count"]),
            ocr_avg_confidence=float(stats["avg_confidence"]),
            fields_matched=fields_matched,
            fields_compared=fields_compared,
        )
    except Exception as exc:
        return ApplicationReviewResult(
            application_id=application.application_id,
            image_path=str(image_path),
            approved=False,
            application_matches_label=False,
            ttb_compliant=False,
            confidence=0.0,
            summary=f"Review failed: {exc}",
            application=application,
            label_fields=TtbLabelFields(product_type=application.product_type),
            field_comparisons=[],
            compliance_issues=[],
            processing_seconds=time.perf_counter() - started,
            error=str(exc),
        )


def _compare_application_to_label(
    application: LabelApplication,
    label: TtbLabelFields,
    label_raw_text: str,
) -> list[FieldComparison]:
    """Build full TTB checklist — every required field on application and label."""
    rules = rules_for(application.product_type)
    comparisons: list[FieldComparison] = []

    for rule in rules:
        comparisons.append(
            _evaluate_field_check(rule, application, label, label_raw_text)
        )

    return comparisons


def _evaluate_field_check(
    rule,
    application: LabelApplication,
    label: TtbLabelFields,
    label_raw_text: str,
) -> FieldComparison:
    app_value = _application_value(application, rule.key)
    label_value = _label_value(label, rule.key)
    req_app = field_required_on_application(rule, application)
    req_label = field_required_on_label(rule, application)
    present_app = _field_present_on_application(rule.key, app_value, application)
    present_label = _field_present_on_label(
        rule.key, label, label_value, label_raw_text, application
    )

    display_app = _format_checklist_value(
        rule.key, app_value, present_app, application=application, for_label=False
    )
    display_label = _format_checklist_value(
        rule.key,
        label_value,
        present_label,
        application=application,
        label_raw_text=label_raw_text,
        for_label=True,
    )

    notes: list[str] = []
    matches = True

    if rule.key == "health_warning":
        if req_label and not present_label:
            matches = False
            notes.append("Government warning required on label (27 U.S.C. §214)")
        elif present_label:
            notes.append("Government warning detected on label artwork")
        else:
            notes.append("Label-only TTB requirement (not on application form)")
        return FieldComparison(
            field_name=rule.label,
            application_value="N/A",
            label_value="Present" if present_label else None,
            matches=matches,
            present_on_application=False,
            present_on_label=present_label,
            required_on_application=False,
            required_on_label=req_label,
            cfr_reference=rule.cfr_reference,
            form_field=rule.form_field,
            match_required=False,
            note=" · ".join(notes),
        )

    if req_app and not present_app:
        matches = False
        notes.append(f"Required on TTB F 5100.31 application ({rule.form_field or 'form'})")
        if rule.key == "alcohol_content" and present_label and label_value:
            if "(not ABV %)" in str(label_value):
                notes.append(f"Label shows {label_value} — application must declare ABV %")
            else:
                notes.append(
                    f"Label shows {label_value} but application form is missing ABV declaration"
                )

    if req_label and not present_label:
        matches = False
        notes.append(f"Required on label per {rule.cfr_reference.split('—')[0].strip()}")

    if rule.match_required and present_app and present_label and app_value:
        value_matches, match_note, _ = values_match_with_text(
            rule.key,
            app_value,
            label_value,
            label_raw_text,
            country_of_origin=application.country_of_origin,
            is_import=application.is_import,
        )
        if not value_matches:
            matches = False
            if match_note:
                notes.append(match_note)
        elif match_note:
            notes.append(match_note)
    elif rule.match_required and present_app and not present_label:
        matches = False
        if not any("label" in n.lower() for n in notes):
            notes.append("Declared on application but not readable on label artwork")

    if not req_app and not req_label and not present_app and not present_label:
        notes.append("Optional for this product type")
    elif not req_app and present_app and not rule.match_required:
        notes.append("Present on application; state/country checked on label")
    elif present_app and present_label and matches and not notes:
        notes.append("Present on application and label")

    return FieldComparison(
        field_name=rule.label,
        application_value=display_app,
        label_value=display_label,
        matches=matches,
        present_on_application=present_app,
        present_on_label=present_label,
        required_on_application=req_app,
        required_on_label=req_label,
        cfr_reference=rule.cfr_reference,
        form_field=rule.form_field,
        match_required=rule.match_required,
        note=" · ".join(notes),
    )


def _field_present_on_application(key: str, app_value: str | None, application: LabelApplication) -> bool:
    if key == "health_warning":
        return False
    return _is_present(app_value, key)


def _field_present_on_label(
    key: str,
    label: TtbLabelFields,
    label_value: str | None,
    label_raw_text: str,
    application: LabelApplication,
) -> bool:
    if key == "health_warning":
        return has_health_warning(label_raw_text) or bool(label.health_warning)

    if _is_present(label_value, key):
        return True

    if key == "name_and_address":
        if _extract_address(label_raw_text):
            return True
        if application.name_and_address and jurisdiction_present_on_label(
            label_raw_text,
            application.name_and_address,
            country_of_origin=application.country_of_origin,
            is_import=application.is_import,
        ):
            return True
        return bool(label_jurisdiction_display(label_raw_text))

    if key == "alcohol_content":
        if _is_present(label_value, key):
            return True
        return bool(_extract_alcohol_statement(label_raw_text, None))

    app_value = _application_value(application, key)
    if not app_value:
        return False

    if key in {"brand_name", "class_type", "net_contents", "sulfite_declaration", "country_of_origin"}:
        _, _, present = values_match_with_text(
            key,
            app_value,
            label_value,
            label_raw_text,
            country_of_origin=application.country_of_origin,
            is_import=application.is_import,
        )
        return present

    return text_contains(label_raw_text, app_value)


def _format_checklist_value(
    key: str,
    value: str | None,
    present: bool,
    *,
    application: LabelApplication | None = None,
    label_raw_text: str = "",
    for_label: bool = False,
) -> str | None:
    if key == "health_warning":
        return "Present" if present else None
    if key == "name_and_address":
        if for_label:
            label_jurisdiction = label_jurisdiction_display(label_raw_text)
            if label_jurisdiction:
                return label_jurisdiction
            if value:
                return value
            if _extract_address(label_raw_text):
                return "Importer/bottler line detected"
            return "Present" if present else None
        jurisdiction = jurisdiction_display(
            value or (application.name_and_address if application else None),
            country_of_origin=application.country_of_origin if application else None,
            is_import=application.is_import if application else False,
        )
        if jurisdiction:
            return jurisdiction
        return "Present" if present else None
    if present and value:
        return value
    if present:
        return "Present"
    return None


def _application_value(application: LabelApplication, key: str) -> str | None:
    if key == "health_warning":
        return None
    value = getattr(application, key, None)
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _label_value(label: TtbLabelFields, key: str) -> str | None:
    value = getattr(label, key, None)
    if isinstance(value, bool):
        return "yes" if value else "no"
    return value


def _is_present(value: str | None, key: str) -> bool:
    if key == "health_warning":
        return str(value).lower() in {"yes", "true", "1"}
    return bool(value and str(value).strip())


def _confidence_score(comparisons, compliance_issues, approved: bool, ocr_stats_dict: dict) -> float:
    if not comparisons:
        return float(ocr_stats_dict.get("avg_confidence", 0.0)) * 0.5
    matched = sum(1 for c in comparisons if c.matches)
    ratio = matched / len(comparisons)
    penalty = 0.1 * sum(1 for i in compliance_issues if i.severity == "error")
    ocr_factor = float(ocr_stats_dict.get("avg_confidence", 0.0))
    score = (ratio * 0.8 + ocr_factor * 0.2) - penalty
    if approved:
        return min(0.95, max(0.75, 0.65 + score * 0.3))
    return max(0.15, score * 0.6)


def _build_summary(approved, app_matches, ttb_compliant, failures, issues) -> str:
    if approved:
        if ttb_compliant:
            return "No mismatches: application fields match label artwork."
        return (
            "No mismatches between application and label artwork. "
            "Some TTB label requirements could not be fully verified via OCR."
        )

    parts = []
    if not app_matches:
        unreadable_on_label = [
            c.field_name
            for c in failures
            if c.note and "not readable on label" in c.note.lower()
        ]
        unreadable_on_application = [
            c.field_name
            for c in failures
            if c.note and (
                "not readable on application" in c.note.lower()
                or "required on ttb f 5100.31 application" in c.note.lower()
            )
        ]
        mismatch_only = [
            c.field_name
            for c in failures
            if c.field_name not in unreadable_on_label and c.field_name not in unreadable_on_application
        ]
        if mismatch_only:
            parts.append(f"Application vs label mismatch ({', '.join(mismatch_only)})")
        if unreadable_on_label:
            parts.append(
                f"Label artwork unreadable for {', '.join(unreadable_on_label)} — resubmit clearer images"
            )
        if unreadable_on_application:
            parts.append(
                f"Application form unreadable for {', '.join(unreadable_on_application)} — verify PDF text layer or resubmit"
            )
        if not mismatch_only and not unreadable_on_label and not unreadable_on_application:
            failed = ", ".join(c.field_name for c in failures)
            parts.append(f"Application vs label mismatch ({failed})")
    if not ttb_compliant:
        warnings = [i.message for i in issues if i.severity in {"error", "warning"}]
        if warnings:
            parts.append(warnings[0])
    return ". ".join(parts) if parts else "Review failed."


def _needs_label_ocr_retry(
    application: LabelApplication,
    ocr_text: str,
    ocr_lines: list,
) -> bool:
    """One targeted retry when critical label fields are still unreadable."""
    from label_matcher.ttb.extractors import normalize_alcohol
    from label_matcher.ttb.rules import field_required_on_label, rules_for

    statement = _extract_alcohol_statement(ocr_text, ocr_lines)
    if application.alcohol_content:
        if application_abv_verified_on_label(application.alcohol_content, ocr_text, ocr_lines):
            pass
        elif statement and normalize_alcohol(statement) == normalize_alcohol(application.alcohol_content):
            pass
        else:
            return True
    elif application.product_type == ProductType.DISTILLED_SPIRITS and not statement:
        return True

    for rule in rules_for(application.product_type):
        if rule.key != "name_and_address" or not field_required_on_label(rule, application):
            continue
        if jurisdiction_present_on_label(
            ocr_text,
            application.name_and_address,
            country_of_origin=application.country_of_origin,
            is_import=application.is_import,
        ) or _extract_address(ocr_text):
            return False
        return True
    return False


def _ocr_label_artwork(
    image_path: Path,
    *,
    label_paths: list[Path] | None = None,
    product_type: str = "",
    fast: bool = False,
    aggressive: bool = False,
) -> tuple[list[OcrLine], str]:
    """OCR embedded PDF label artwork."""
    from concurrent.futures import ThreadPoolExecutor

    paths = label_paths or [image_path]
    if len(paths) == 1:
        return read_label_image(
            paths[0],
            product_type=product_type,
            fast=fast,
            aggressive=aggressive,
        )

    all_lines: list[OcrLine] = []
    text_blocks: list[str] = []
    with ThreadPoolExecutor(max_workers=min(4, len(paths))) as executor:
        results = list(
            executor.map(
                lambda path: read_label_image(
                    path,
                    product_type=product_type,
                    fast=fast,
                    aggressive=aggressive,
                ),
                paths,
            )
        )
    for index, (lines, text) in enumerate(results, start=1):
        all_lines.extend(lines)
        if text.strip():
            text_blocks.append(f"--- Label {index} ({paths[index - 1].name}) ---\n{text}")

    combined = "\n\n".join(text_blocks)
    return all_lines, combined
