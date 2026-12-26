$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw 'Run setup-local.ps1 first.' }
$env:DJANGO_DEBUG = 'True'
& $py manage.py runserver 127.0.0.1:8000 --noreload --no-color
