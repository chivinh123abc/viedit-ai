$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) {
        $installedPython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
        if (Test-Path -LiteralPath $installedPython) {
            & $installedPython -m venv .venv
        } elseif (Get-Command py -ErrorAction SilentlyContinue) {
            py -3.13 -m venv .venv
        } else {
            throw 'Cần cài Python 3.13 trước khi chạy setup.'
        }
        if ($LASTEXITCODE -ne 0) { throw 'Không tạo được môi trường Python.' }
    }
    & $venvPython -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))"
    if ($LASTEXITCODE -ne 0) { throw '.venv phải dùng Python 3.13.' }
    if (-not (Test-Path -LiteralPath '.env')) {
        Copy-Item -LiteralPath '.env.example' -Destination '.env'
    }
    Write-Output 'Môi trường Python 3.13 đã sẵn sàng.'
} finally {
    Pop-Location
}
