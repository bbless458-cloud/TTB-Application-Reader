from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ProductType(str, Enum):
    WINE = "wine"
    MALT_BEVERAGE = "malt_beverage"
    DISTILLED_SPIRITS = "distilled_spirits"
    UNKNOWN = "unknown"


@dataclass
class OcrLine:
    text: str
    confidence: float
    bbox: list[list[float]]


@dataclass
class LabelApplication:
    """Submitted COLA / label approval application data."""

    application_id: str
    product_type: ProductType
    brand_name: str
    class_type: str
    net_contents: str
    alcohol_content: str | None = None
    name_and_address: str | None = None
    sulfite_declaration: str | None = None
    country_of_origin: str | None = None
    is_import: bool = False
    image_file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "application_id": self.application_id,
            "product_type": self.product_type.value,
            "brand_name": self.brand_name,
            "class_type": self.class_type,
            "net_contents": self.net_contents,
            "alcohol_content": self.alcohol_content,
            "name_and_address": self.name_and_address,
            "sulfite_declaration": self.sulfite_declaration,
            "country_of_origin": self.country_of_origin,
            "is_import": self.is_import,
        }


@dataclass
class TtbLabelFields:
    product_type: ProductType
    brand_name: str | None = None
    class_type: str | None = None
    alcohol_content: str | None = None
    net_contents: str | None = None
    name_and_address: str | None = None
    sulfite_declaration: str | None = None
    health_warning: bool = False
    country_of_origin: str | None = None
    raw_text: str = ""
    extraction_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "product_type": self.product_type.value,
            "brand_name": self.brand_name,
            "class_type": self.class_type,
            "alcohol_content": self.alcohol_content,
            "net_contents": self.net_contents,
            "name_and_address": self.name_and_address,
            "sulfite_declaration": self.sulfite_declaration,
            "health_warning": self.health_warning,
            "country_of_origin": self.country_of_origin,
            "extraction_notes": self.extraction_notes,
        }


@dataclass
class FieldComparison:
    field_name: str
    application_value: str | None
    label_value: str | None
    matches: bool
    present_on_label: bool
    required_on_label: bool
    note: str = ""
    present_on_application: bool = False
    required_on_application: bool = False
    cfr_reference: str = ""
    form_field: str = ""
    match_required: bool = False


@dataclass
class ComplianceIssue:
    rule_id: str
    severity: str
    message: str
    cfr_reference: str = ""


@dataclass
class ApplicationReviewResult:
    application_id: str
    image_path: str
    approved: bool
    application_matches_label: bool
    ttb_compliant: bool
    confidence: float
    summary: str
    application: LabelApplication
    label_fields: TtbLabelFields
    field_comparisons: list[FieldComparison]
    compliance_issues: list[ComplianceIssue]
    notes: list[str] = field(default_factory=list)
    processing_seconds: float = 0.0
    ocr_line_count: int = 0
    ocr_avg_confidence: float = 0.0
    fields_matched: int = 0
    fields_compared: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "application_id": self.application_id,
            "image_path": self.image_path,
            "approved": self.approved,
            "application_matches_label": self.application_matches_label,
            "ttb_compliant": self.ttb_compliant,
            "confidence": self.confidence,
            "summary": self.summary,
            "processing_seconds": self.processing_seconds,
            "ocr_line_count": self.ocr_line_count,
            "ocr_avg_confidence": self.ocr_avg_confidence,
            "fields_matched": self.fields_matched,
            "fields_compared": self.fields_compared,
            "field_match_rate": (
                self.fields_matched / self.fields_compared if self.fields_compared else 0.0
            ),
            "error": self.error,
            "application": self.application.to_dict(),
            "label_fields": self.label_fields.to_dict(),
            "field_comparisons": [
                {
                    "field": c.field_name,
                    "application": c.application_value,
                    "label": c.label_value,
                    "matches": c.matches,
                    "present_on_application": c.present_on_application,
                    "present_on_label": c.present_on_label,
                    "required_on_application": c.required_on_application,
                    "required_on_label": c.required_on_label,
                    "cfr_reference": c.cfr_reference,
                    "form_field": c.form_field,
                    "match_required": c.match_required,
                    "note": c.note,
                }
                for c in self.field_comparisons
            ],
            "compliance_issues": [
                {
                    "rule_id": i.rule_id,
                    "severity": i.severity,
                    "message": i.message,
                    "cfr_reference": i.cfr_reference,
                }
                for i in self.compliance_issues
            ],
            "notes": self.notes,
        }
