#!/usr/bin/env pwsh
# One-time environment setup for TTB Label Application Reviewer.
# Usage: .\setup.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "TTB Label Application Reviewer — setup" -ForegroundColor Cyan
Write-Host ""

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3.10+ is required. Install from https://www.python.org/downloads/"
}

$version = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
$major, $minor = $version.Split(".")
if ([int]$major -lt 3 -or ([int]$major -eq 3 -and [int]$minor -lt 10)) {
    Write-Error "Python 3.10+ is required (found $version)."
}

if (-not (Test-Path ".\.venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
}

Write-Host "Installing dependencies (editable install)..."
.\.venv\Scripts\pip.exe install --upgrade pip
.\.venv\Scripts\pip.exe install -e .

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host "  .\run.ps1              Start the web UI at http://127.0.0.1:7860"
Write-Host "  .\run.ps1 -Share       Start with a public Gradio demo link"
Write-Host "  label-match review <file.pdf>   Review from the command line"
Write-Host "  python scripts/benchmark.py     Run bundled sample benchmark"
