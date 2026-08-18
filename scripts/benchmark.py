"""Run a local benchmark on bundled sample PDFs."""

from __future__ import annotations

import argparse
import time

from label_matcher.ocr import warmup_ocr
from label_matcher.samples import discover_sample_pdfs
from label_matcher.ttb.reviewer import review_ttb_application


def _print_verbose(result) -> None:
    print(f"  App ABV: {result.application.alcohol_content} | Label: {result.label_fields.alcohol_content}")
    address = result.application.name_and_address or ""
    if address:
        print(f"  App address: {address[:80]}")
    for comp in result.field_comparisons:
        if comp.field_name not in ("Alcohol Content", "Name & Address (State/Country)"):
            continue
        note = (comp.note or "")[:100]
        print(
            f"  {comp.field_name}: match={comp.matches} "
            f"app={comp.application_value} label={comp.label_value}"
        )
        if note:
            print(f"    {note}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark TTB PDF reviews on bundled samples.")
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Print ABV and name/address details for each sample.",
    )
    args = parser.parse_args()

    applications = discover_sample_pdfs()
    if not applications:
        print("No sample PDFs found in samples/ or test_images/.")
        return

    print(f"Found {len(applications)} PDF(s)")
    print("Warming up OCR models...")
    warmup_start = time.perf_counter()
    warmup_ocr()
    print(f"  Warmup: {time.perf_counter() - warmup_start:.1f}s\n")

    results = []
    batch_start = time.perf_counter()
    for index, app_path in enumerate(applications, start=1):
        print(f"[{index}/{len(applications)}] {app_path.name}")
        result = review_ttb_application(app_path)
        results.append(result)

        print(f"  Approved: {result.approved}")
        print(f"  Time: {result.processing_seconds:.1f}s")
        print(f"  Fields: {result.fields_matched}/{result.fields_compared}")
        if result.error:
            print(f"  Error: {result.error}")
        else:
            print(f"  Summary: {result.summary}")
        if args.verbose:
            _print_verbose(result)
        print()

    total_time = time.perf_counter() - batch_start
    avg_time = sum(r.processing_seconds for r in results) / len(results)
    approved = sum(1 for r in results if r.approved)

    print("=" * 50)
    print(f"Reviewed {len(results)}: {approved} approved, avg {avg_time:.1f}s/review, {total_time:.0f}s total")


if __name__ == "__main__":
    main()
