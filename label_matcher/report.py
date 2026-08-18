from __future__ import annotations

import pandas as pd

from label_matcher.models import ApplicationReviewResult


def parsed_application_dataframe(result: ApplicationReviewResult) -> pd.DataFrame:
    app = result.application
    rows = [
        ("Application ID", app.application_id),
        ("Product type", app.product_type.value.replace("_", " ").title()),
        ("Brand name", app.brand_name or "—"),
        ("Class / type", app.class_type or "—"),
        ("Net contents", app.net_contents or "—"),
        ("Alcohol content", app.alcohol_content or "—"),
        ("Name / address", app.name_and_address or "—"),
        ("Sulfite declaration", app.sulfite_declaration or "—"),
        ("Country of origin", app.country_of_origin or "—"),
        ("Import", "Yes" if app.is_import else "No"),
    ]
    return pd.DataFrame(rows, columns=["Field", "Application value"])


def _presence_cell(present: bool, required: bool) -> str:
    if present:
        return "✓ Present"
    if required:
        return "✗ Missing"
    return "— Not required"


def field_checks_dataframe(result: ApplicationReviewResult) -> pd.DataFrame:
    rows = []
    for comp in result.field_comparisons:
        rows.append(
            {
                "Field": comp.field_name,
                "TTB required": _required_label(comp),
                "Application (F 5100.31)": _presence_cell(
                    comp.present_on_application, comp.required_on_application
                ),
                "Label artwork": _presence_cell(comp.present_on_label, comp.required_on_label),
                "Values match": "✓" if comp.matches else "✗",
                "CFR reference": comp.cfr_reference or "—",
                "Note": comp.note or "",
                "_pass": 1 if comp.matches else 0,
            }
        )
    return pd.DataFrame(rows)


def _required_label(comp) -> str:
    parts = []
    if comp.required_on_application:
        parts.append("Application")
    if comp.required_on_label:
        parts.append("Label")
    if not parts:
        return "Optional"
    return " + ".join(parts)


def verdict_dataframe(result: ApplicationReviewResult) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Check": "No mismatches", "Result": "✓ Pass" if result.approved else "✗ Fail"},
            {
                "Check": "Application matches label",
                "Result": "✓ Pass" if result.application_matches_label else "✗ Fail",
            },
            {
                "Check": "TTB compliant",
                "Result": "✓ Pass" if result.ttb_compliant else "✗ Fail",
            },
            {
                "Check": "Required fields passed",
                "Result": (
                    f"{result.fields_matched}/{result.fields_compared}"
                    if result.fields_compared
                    else "—"
                ),
            },
            {"Check": "Processing time", "Result": f"{result.processing_seconds:.1f}s"},
        ]
    )


def compliance_dataframe(result: ApplicationReviewResult) -> pd.DataFrame:
    if not result.compliance_issues:
        return pd.DataFrame(
            [{"Severity": "—", "Issue": "No TTB compliance issues detected.", "Reference": ""}]
        )
    return pd.DataFrame(
        [
            {
                "Severity": issue.severity.upper(),
                "Issue": issue.message,
                "Reference": issue.cfr_reference or "—",
            }
            for issue in result.compliance_issues
        ]
    )


def field_checks_display_dataframe(result: ApplicationReviewResult) -> pd.DataFrame:
    """Full TTB checklist for the UI — required fields on application and label."""
    rows = []
    for comp in result.field_comparisons:
        status = "Pass" if comp.matches else "Fail"
        rows.append(
            {
                "Field": comp.field_name,
                "Required": _required_label(comp),
                "Application": _truncate(
                    comp.application_value
                    if comp.application_value is not None
                    else _presence_cell(comp.present_on_application, comp.required_on_application),
                    36,
                ),
                "Label": _truncate(
                    comp.label_value
                    if comp.label_value is not None
                    else _presence_cell(comp.present_on_label, comp.required_on_label),
                    36,
                ),
                "Result": status,
                "CFR": _truncate(comp.cfr_reference or "—", 40),
            }
        )
    return pd.DataFrame(rows)


def _truncate(value: str, max_len: int) -> str:
    text = str(value).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def format_review_summary(result: ApplicationReviewResult) -> str:
    app = result.application
    approved = result.approved
    status = "NO MISMATCHES" if approved else "MISMATCH FOUND"
    icon = "✓" if approved else "✗"

    product_bits = [
        bit
        for bit in (
            app.brand_name,
            app.class_type,
            app.net_contents,
            app.alcohol_content,
        )
        if bit
    ]
    product_line = " · ".join(product_bits) if product_bits else "—"

    match_rate = (
        f"{result.fields_matched}/{result.fields_compared} required"
        if result.fields_compared
        else "—"
    )

    lines = [
        f"## {icon} {status}",
        "",
        f"**TTB ID {app.application_id}**",
        "",
        product_line,
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Matches application | {'Yes' if result.application_matches_label else 'No'} |",
        f"| TTB compliant | {'Yes' if result.ttb_compliant else 'No'} |",
        f"| Required fields passed | {match_rate} |",
        f"| Review time | {result.processing_seconds:.1f}s |",
        "",
        result.summary,
    ]
    if result.error:
        lines.extend(["", f"**Error:** {result.error}"])
    return "\n".join(lines)


def format_batch_summary(results: list[ApplicationReviewResult]) -> str:
    approved = sum(1 for r in results if r.approved)
    avg_time = sum(r.processing_seconds for r in results) / len(results)
    return (
        f"## Batch complete\n\n"
        f"Reviewed **{len(results)}** PDF(s): **{approved}** approved, "
        f"**{len(results) - approved}** not approved · "
        f"avg **{avg_time:.1f}s**/review"
    )


def format_issues_markdown(result: ApplicationReviewResult) -> str:
    failed_checks = [
        comp
        for comp in result.field_comparisons
        if not comp.matches
        and (comp.required_on_label or comp.required_on_application)
    ]
    blocking = [issue for issue in result.compliance_issues if issue.severity == "error"]
    warnings = [issue for issue in result.compliance_issues if issue.severity != "error"]

    if not failed_checks and not blocking and not warnings:
        return ""

    lines = ["### Issues"]
    for comp in failed_checks:
        note = f" ({comp.note})" if comp.note else ""
        lines.append(
            f"- **{comp.field_name}** [{comp.cfr_reference}] — "
            f"application: `{comp.application_value or '—'}` · "
            f"label: `{comp.label_value or '—'}`{note}"
        )
    for issue in blocking:
        lines.append(f"- **{issue.message}**")
    for issue in warnings:
        lines.append(f"- _{issue.message}_")
    return "\n".join(lines)


def batch_checks_overview_dataframe(results: list[ApplicationReviewResult]) -> pd.DataFrame:
    rows = []
    for result in results:
        rows.append(
            {
                "TTB ID": result.application_id,
                "Brand": result.application.brand_name or "—",
                "Result": "Approved" if result.approved else "Not approved",
                "Fields": (
                    f"{result.fields_matched}/{result.fields_compared}"
                    if result.fields_compared
                    else "—"
                ),
                "Time": f"{result.processing_seconds:.1f}s",
            }
        )
    return pd.DataFrame(rows)


def build_review_report(result: ApplicationReviewResult) -> dict[str, pd.DataFrame]:
    return {
        "parsed": parsed_application_dataframe(result),
        "checks": field_checks_dataframe(result),
        "verdict": verdict_dataframe(result),
        "compliance": compliance_dataframe(result),
    }
