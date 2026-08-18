#!/usr/bin/env pwsh
# Push this project to GitHub for assignment submission.
#
# Prerequisites:
#   1. Install Git: https://git-scm.com/download/win
#   2. Create an empty repo on GitHub (no README/license — we have those)
#   3. Run: .\scripts\push-to-github.ps1 -RepoUrl "https://github.com/YOU/label-matcher.git"

param(
    [Parameter(Mandatory = $true)]
    [string]$RepoUrl
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$git = Get-Command git -ErrorAction SilentlyContinue
if (-not $git) {
    Write-Error @"
Git is not installed or not on PATH.
Install from https://git-scm.com/download/win then open a new PowerShell window.
"@
}

if (-not (Test-Path ".git")) {
    Write-Host "Initializing git repository..."
    git init -b main
}

Write-Host "Staging files (respecting .gitignore)..."
git add -A
git status --short

$status = git status --porcelain
if (-not $status) {
    Write-Host "Nothing to commit — working tree clean."
} else {
    git commit -m @"
Submit TTB Label Application Reviewer v1.0.0

- Gradio web UI and CLI for TTB F 5100.31 PDF review
- Local OCR verification against label artwork
- Bundled sample PDFs, docs, setup/run scripts
"@
}

$remotes = git remote 2>$null
if ($remotes -contains "origin") {
    git remote set-url origin $RepoUrl
} else {
    git remote add origin $RepoUrl
}

Write-Host ""
Write-Host "Pushing to $RepoUrl ..."
git push -u origin main

Write-Host ""
Write-Host "Done. Submission repo:" -ForegroundColor Green
Write-Host ($RepoUrl -replace '\.git$', '')
