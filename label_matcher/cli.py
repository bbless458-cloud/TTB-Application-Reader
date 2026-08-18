from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from label_matcher.ttb.reviewer import review_ttb_application

app = typer.Typer(
    name="label-match",
    help="Local TTB application reviewer — parse COLA, extract label, verify.",
    add_completion=False,
)
console = Console()


@app.command("review")
def review_cmd(
    application: Annotated[
        Path,
        typer.Argument(help="TTB F 5100.31 PDF application", exists=True),
    ],
    json_output: Annotated[bool, typer.Option("--json", help="Print JSON result")] = False,
) -> None:
    """Review a TTB application: parse sections, extract label, verify compliance."""
    try:
        result = review_ttb_application(application)
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if json_output:
        console.print_json(json.dumps(result.to_dict(), indent=2))
        raise typer.Exit(code=0 if result.approved else 2)

    verdict = "[green]APPROVED[/green]" if result.approved else "[red]NOT APPROVED[/red]"
    console.print(
        Panel(
            f"{verdict}\n{result.summary}\n\nConfidence: {result.confidence:.0%} | "
            f"Time: {result.processing_seconds:.1f}s",
            title=f"Application {result.application_id}",
            border_style="green" if result.approved else "red",
        )
    )

    app_table = Table(title="Parsed Application Sections")
    app_table.add_column("Field")
    app_table.add_column("Value")
    for label, val in [
        ("Product Type", result.application.product_type.value),
        ("Brand", result.application.brand_name),
        ("Class / Type", result.application.class_type),
        ("Net Contents", result.application.net_contents),
        ("Alcohol", result.application.alcohol_content),
        ("Name / Address", result.application.name_and_address),
    ]:
        app_table.add_row(label, str(val or "—"))
    console.print(app_table)

    comp_table = Table(title="Application vs Label Artwork")
    comp_table.add_column("Field")
    comp_table.add_column("Application")
    comp_table.add_column("Label")
    comp_table.add_column("Match")
    for comp in result.field_comparisons:
        comp_table.add_row(
            comp.field_name,
            comp.application_value or "—",
            comp.label_value or "—",
            "yes" if comp.matches else "no",
        )
    console.print(comp_table)

    if result.compliance_issues:
        issue_table = Table(title="TTB Compliance Issues")
        issue_table.add_column("Severity")
        issue_table.add_column("Issue")
        for issue in result.compliance_issues:
            issue_table.add_row(issue.severity, issue.message)
        console.print(issue_table)

    raise typer.Exit(code=0 if result.approved else 2)


@app.command("batch")
def batch_review(
    applications_dir: Annotated[
        Path,
        typer.Argument(help="Directory of TTB PDF applications", exists=True),
    ],
    output: Annotated[
        Path,
        typer.Option("--output", "-o", help="CSV output path"),
    ] = Path("review_results.csv"),
) -> None:
    """Batch-review all TTB applications in a directory."""
    import pandas as pd

    apps = sorted(
        path
        for path in applications_dir.iterdir()
        if path.suffix.lower() == ".pdf"
    )
    if not apps:
        console.print("[red]No PDF application files found.[/red]")
        raise typer.Exit(code=1)

    results = [review_ttb_application(path) for path in apps]
    pd.json_normalize([r.to_dict() for r in results]).to_csv(output, index=False)
    approved = sum(1 for r in results if r.approved)
    console.print(f"Reviewed {len(results)}: {approved} approved, {len(results) - approved} not approved")
    console.print(f"Results saved to {output}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
