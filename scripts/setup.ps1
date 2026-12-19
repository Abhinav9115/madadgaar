$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
python -m venv .venv
if ($LASTEXITCODE) { throw "Python 3.12 is required for this lock." }
& .\.venv\Scripts\python.exe -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if ($LASTEXITCODE) { throw "Dependency installation failed." }
if (!(Test-Path frontend/dist/index.html)) {
    Push-Location frontend
    try {
        npm.cmd install --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE) { throw "Install failed" }
        npm.cmd run build
        if ($LASTEXITCODE) { throw "Frontend build failed" }
    } finally { Pop-Location }
}
Write-Output "Ready. Open Start-Madadgaar.cmd."