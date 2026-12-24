param([switch]$WithML)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (!(Test-Path -LiteralPath 'frontend/README.md')) {
        throw "Missing frontend. Run git submodule update --init --recursive."
    }
    foreach ($part in 'backend\api', 'ai-service\ai_service') {
        if (!(Test-Path -LiteralPath "$part\__init__.py")) {
            throw "Missing $part. Run git submodule update --init --recursive."
        }
    }

    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $python)) {
        $installed = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
        if (Test-Path -LiteralPath $installed) {
            & $installed -m venv .venv
        } elseif (Get-Command py -ErrorAction SilentlyContinue) {
            py -3.13 -m venv .venv
        } else {
            python -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))"
            if ($LASTEXITCODE) { throw 'Python 3.13 is required.' }
            python -m venv .venv
        }
        if ($LASTEXITCODE) { throw 'Could not create a Python 3.13 virtual environment.' }
    }
    & $python -c "import sys; print(sys.version); sys.exit(sys.version_info[:2] != (3, 13))"
    if ($LASTEXITCODE) { throw 'Existing .venv must use Python 3.13.' }
    $requirements = if ($WithML) { 'requirements-ml.txt' } else { 'requirements.txt' }
    & $python -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
    if (!(Test-Path -LiteralPath .env)) {
        Copy-Item -LiteralPath .env.example -Destination .env
    }
    foreach ($dir in 'data', 'private', 'uploads', 'exports', '.cache') {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    & $python -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw 'Workspace tests failed.' }
} finally {
    Pop-Location
}
