$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python build_release.py --format native
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
