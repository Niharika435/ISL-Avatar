# Run from the project root. Zips your whole project without installed packages,
# caches or the downloaded dataset.
$ErrorActionPreference = "Stop"
$stage = Join-Path $env:TEMP "ISL-Avatar-submission"
$zip = Join-Path (Split-Path $PWD -Parent) "ISL-Avatar-submission.zip"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }

robocopy $PWD $stage /E /XD node_modules dist .venv venv __pycache__ .pytest_cache .git isl500 /XF .env* *.pyc *.zip | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy failed (robocopy code $LASTEXITCODE)." }

Compress-Archive -Path "$stage\*" -DestinationPath $zip -Force
Write-Host "Created $zip"
