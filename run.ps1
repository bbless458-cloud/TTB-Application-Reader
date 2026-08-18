# Start the TTB Label Application Reviewer web UI.
#
# First-time setup:  .\setup.ps1
# Local UI:          .\run.ps1
# Public demo link:  .\run.ps1 -Share

param(
    [switch]$Share,
    [int]$Port = 7860
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "Virtual environment not found. Running setup..."
    & "$PSScriptRoot\setup.ps1"
}

if ($Share) {
    $env:LABEL_MATCH_SHARE = "1"
    $env:LABEL_MATCH_HOST = "0.0.0.0"
}

$env:LABEL_MATCH_PORT = "$Port"

Write-Host ""
Write-Host "Starting TTB Label Application Reviewer on port $Port..."
if ($Share) {
    Write-Host "Public share link will appear below once the server starts."
}
Write-Host "Open http://127.0.0.1:$Port after OCR models finish loading."
Write-Host ""

& $venvPython -m label_matcher.app
