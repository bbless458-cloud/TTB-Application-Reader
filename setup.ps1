# One-time environment setup for TTB Label Application Reviewer.
# Usage: .\setup.ps1
# Windows PowerShell 5.1+ compatible.

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "TTB Label Application Reviewer - setup" -ForegroundColor Cyan
Write-Host ""

function Find-Python {
    $candidates = @(
        (Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        (Get-Command py -ErrorAction SilentlyContinue | ForEach-Object { "py" })
    ) | Where-Object { $_ }
    if ($candidates) { return $candidates[0] }
    return $null
}

$python = Find-Python
if (-not $python) {
    throw "Python 3.10+ is required. Install from https://www.python.org/downloads/ and enable 'Add Python to PATH'."
}

if ($python -eq "py") {
    $version = & py -3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    $pythonCmd = { & py -3 @args }
} else {
    $version = & $python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    $pythonCmd = { & $python @args }
}

$major, $minor = $version.Split(".")
if ([int]$major -lt 3 -or ([int]$major -eq 3 -and [int]$minor -lt 10)) {
    throw "Python 3.10+ is required (found $version)."
}

$venvPath = Join-Path $PSScriptRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$venvPip = Join-Path $venvPath "Scripts\pip.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment..."
    if ($python -eq "py") {
        & py -3 -m venv $venvPath
    } else {
        & $python -m venv $venvPath
    }
}

Write-Host "Installing dependencies (editable install)..."
& $venvPip install --upgrade pip
& $venvPip install -e .

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host '  .\run.ps1                         Start the web UI at http://127.0.0.1:7860'
Write-Host '  .\run.ps1 -Share                  Start with a public Gradio demo link'
Write-Host '  label-match review path\to.pdf    Review from the command line'
Write-Host '  python scripts\benchmark.py       Run bundled sample benchmark'
