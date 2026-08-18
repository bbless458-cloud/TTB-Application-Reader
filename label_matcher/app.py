from __future__ import annotations

import os
from pathlib import Path

import gradio as gr
import pandas as pd

from label_matcher.report import (
    batch_checks_overview_dataframe,
    field_checks_display_dataframe,
    format_batch_summary,
    format_issues_markdown,
    format_review_summary,
)
from label_matcher.samples import discover_sample_pdfs, sample_dropdown_choices
from label_matcher.ttb.reviewer import review_ttb_application

ROOT = Path(__file__).resolve().parent.parent

APPLICATION_FILE_TYPES = [".pdf"]

_EMPTY_DF = pd.DataFrame()


def _upload_path_and_name(upload) -> tuple[Path, str]:
    if isinstance(upload, str):
        path = Path(upload)
        return path, path.name
    if isinstance(upload, dict):
        path = Path(upload.get("path") or upload.get("name") or "")
        orig_name = upload.get("orig_name") or path.name
        return path, orig_name
    path = Path(getattr(upload, "path", None) or getattr(upload, "name", upload))
    orig_name = getattr(upload, "orig_name", None) or path.name
    return path, orig_name


def _resolve_files(files: list | None) -> tuple[list[Path], list[str]]:
    if not files:
        return [], []
    paths: list[Path] = []
    rejected: list[str] = []
    for upload in files:
        path, orig_name = _upload_path_and_name(upload)
        suffix = Path(orig_name).suffix.lower() or path.suffix.lower()
        if not path.exists():
            rejected.append(orig_name)
            continue
        if suffix not in APPLICATION_FILE_TYPES:
            rejected.append(orig_name)
            continue
        paths.append(path)
    return sorted(paths), rejected


def _empty_report(message: str = "Upload a TTB F 5100.31 PDF to begin.") -> tuple:
    return message, _EMPTY_DF, "", []


def review_applications(application_files, progress=gr.Progress()):
    paths, rejected = _resolve_files(application_files)
    if not paths:
        if rejected:
            names = ", ".join(f"`{name}`" for name in rejected)
            return _empty_report(
                f"**PDF only** — rejected: {names}. "
                "Use an official **TTB F 5100.31 PDF** export (.pdf)."
            )
        return _empty_report()

    results = []
    total = len(paths)
    for index, path in enumerate(paths):
        progress((index + 1) / total, desc=f"Reviewing {path.name}")
        results.append(review_ttb_application(path))

    export_payload = [r.to_dict() for r in results]

    if len(results) == 1:
        result = results[0]
        summary = format_review_summary(result)
        checks = field_checks_display_dataframe(result)
        issues = format_issues_markdown(result)
        return summary, checks, issues, export_payload

    summary = format_batch_summary(results)
    checks = pd.concat(
        [
            field_checks_display_dataframe(r).assign(**{"TTB ID": r.application_id})
            for r in results
            if not r.error
        ],
        ignore_index=True,
    )
    if checks.empty:
        checks = _EMPTY_DF

    overview_lines = ["### Applications", ""]
    for row in batch_checks_overview_dataframe(results).to_dict(orient="records"):
        overview_lines.append(
            f"- **{row['TTB ID']}** · {row['Brand']} · **{row['Result']}** · "
            f"{row['Fields']} fields · {row['Time']}"
        )
    summary = summary + "\n\n" + "\n".join(overview_lines)

    issue_blocks = [format_issues_markdown(r) for r in results if format_issues_markdown(r)]
    issues = "\n\n".join(issue_blocks)

    return summary, checks, issues, export_payload


def review_selected_sample(sample_path: str | None, progress=gr.Progress()):
    if not sample_path:
        return _empty_report(
            "No sample selected. Add `.pdf` files to the **`samples/`** folder and restart the app."
        )
    path = Path(sample_path)
    if not path.exists():
        return _empty_report(f"Sample PDF not found: `{path}`")
    return review_applications([str(path)], progress)


def review_all_samples(progress=gr.Progress()):
    paths = discover_sample_pdfs()
    if not paths:
        return _empty_report(
            "No sample PDFs found. Add `.pdf` files to the **`samples/`** folder and restart the app."
        )
    return review_applications([str(path) for path in paths], progress)


def build_app() -> gr.Blocks:
    sample_choices = sample_dropdown_choices()
    default_sample = sample_choices[0][1] if sample_choices else None

    with gr.Blocks(title="TTB Label Application Reviewer") as app:
        gr.Markdown(
            """
            # TTB Label Application Reviewer

            Upload an official **TTB F 5100.31 PDF** to verify label artwork against the application.
            Reviews run locally in about **5 seconds** — no API keys required.
            """
        )

        application_files = gr.File(
            label="TTB application PDF",
            file_count="multiple",
            file_types=APPLICATION_FILE_TYPES,
        )
        with gr.Row():
            run_review = gr.Button("Review upload", variant="primary")

        with gr.Accordion("Sample PDFs", open=bool(sample_choices)):
            if sample_choices:
                gr.Markdown(
                    "Choose a bundled sample from the repo, or add more `.pdf` files to the **`samples/`** folder."
                )
            else:
                gr.Markdown(
                    "No bundled samples yet. Add `.pdf` files to the **`samples/`** folder and restart the app."
                )
            sample_dropdown = gr.Dropdown(
                label="Sample PDF",
                choices=sample_choices,
                value=default_sample,
                interactive=bool(sample_choices),
            )
            with gr.Row():
                run_sample = gr.Button("Review sample", variant="secondary", interactive=bool(sample_choices))
                run_all_samples = gr.Button(
                    "Review all samples",
                    variant="secondary",
                    interactive=len(sample_choices) > 1,
                )

        review_summary = gr.Markdown()

        checks_table = gr.Dataframe(
            label="TTB required-field checklist — application (F 5100.31) vs label artwork",
            interactive=False,
        )

        issues_panel = gr.Markdown()

        with gr.Accordion("Export raw JSON", open=False):
            export_json = gr.JSON(label="Results")

        review_outputs = [
            review_summary,
            checks_table,
            issues_panel,
            export_json,
        ]

        run_review.click(
            fn=review_applications,
            inputs=[application_files],
            outputs=review_outputs,
        )
        run_sample.click(
            fn=review_selected_sample,
            inputs=[sample_dropdown],
            outputs=review_outputs,
        )
        run_all_samples.click(
            fn=review_all_samples,
            outputs=review_outputs,
        )

    return app


def _launch_config() -> dict:
    share = os.getenv("LABEL_MATCH_SHARE", "").lower() in {"1", "true", "yes"}
    host = os.getenv("LABEL_MATCH_HOST", "0.0.0.0" if share else "127.0.0.1")
    port = int(os.getenv("LABEL_MATCH_PORT", "7860"))
    return {"server_name": host, "server_port": port, "share": share}


def main() -> None:
    from label_matcher.ocr import warmup_ocr

    config = _launch_config()
    print("Loading OCR models (first run may take a minute)...")
    warmup_ocr()
    app = build_app()
    print("TTB Label Application Reviewer — PDF-only (~5s/review after warmup)")
    if config["share"]:
        print("Public share link enabled — Gradio will print a shareable URL below.")
    print(f"Local URL: http://127.0.0.1:{config['server_port']}")
    app.launch(theme=gr.themes.Soft(), **config)


if __name__ == "__main__":
    main()
