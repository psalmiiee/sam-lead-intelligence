# Re-check the never-measured leads in batches of 30.
#
# Each run takes the next 30 leads that still have no measurement, so the
# batches never overlap and stopping between any two of them loses nothing.
# Run only ONE copy of this at a time: two runs would check the same leads
# twice and burn the PageSpeed quota.
#
# Usage, from this backend folder:
#     powershell -ExecutionPolicy Bypass -File .\run_batches.ps1
#     powershell -ExecutionPolicy Bypass -File .\run_batches.ps1 -Batches 5
#
# Leave the window open until it prints "All batches finished."
# (This file is deliberately plain ASCII: PowerShell 5.1 reads it as ANSI and
# a stray em dash or curly quote breaks the whole script.)

param(
    [int]$Batches = 3,
    [int]$BatchSize = 30
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "venv python not found at $python"
    exit 1
}

# Business names contain characters the default console encoding cannot print;
# without this the run dies mid-batch with a UnicodeEncodeError.
$env:PYTHONIOENCODING = "utf-8"

$log = Join-Path $PSScriptRoot "refresh_batches.log"
"=== started $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Out-File -FilePath $log -Append -Encoding utf8

for ($i = 1; $i -le $Batches; $i++) {
    Write-Host ""
    Write-Host "=== Batch $i of $Batches ==="
    "=== batch $i of $Batches $(Get-Date -Format 'HH:mm:ss') ===" | Out-File -FilePath $log -Append -Encoding utf8

    # Tee-Object shows progress on screen and keeps the same lines in the log.
    & $python refresh_unmeasured.py --batch-size $BatchSize 2>&1 | Tee-Object -FilePath $log -Append

    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Batch $i exited with code $LASTEXITCODE - stopping so a real error is not repeated."
        exit $LASTEXITCODE
    }
}

Write-Host ""
Write-Host "All batches finished. Log: $log"
