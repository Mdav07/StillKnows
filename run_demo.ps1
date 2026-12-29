# Set up (first run only) and start StillKnows in demo mode.
#   powershell -ExecutionPolicy Bypass -File run_demo.ps1 [-Port 8000]
param([int]$Port = 8000)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
    Write-Host 'Creating .venv ...'
    # Prefer a 64-bit 3.11-3.13: the plain "py -3" may pick a 32-bit build, which has no
    # ready-made NumPy.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $ErrorActionPreference = 'Continue'
        foreach ($v in '3.11', '3.12', '3.13') {
            py "-$v" -c "import sys; sys.exit(sys.maxsize < 2**32)"
            if ($LASTEXITCODE -eq 0) { py "-$v" -m venv .venv; break }
        }
        $ErrorActionPreference = 'Stop'
    }
    if (-not (Test-Path $python)) { python -m venv .venv }
    if (-not (Test-Path $python)) { throw 'Could not create .venv. Install 64-bit Python 3.11 or newer.' }
}
& $python -c "import sys; sys.exit(sys.version_info < (3, 11) or sys.maxsize < 2**32)"
if ($LASTEXITCODE -ne 0) { throw '64-bit Python 3.11 or newer is needed. Delete .venv and try again.' }

& $python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Installing requirements failed.' }

$env:STILLKNOWS_DEMO = '1'
Write-Host "StillKnows (demo mode): http://127.0.0.1:$Port/  (Ctrl+C to stop)"
& $python -m stillknows.server --port $Port
exit $LASTEXITCODE
