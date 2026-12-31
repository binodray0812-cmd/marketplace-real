$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:DJANGO_DEBUG = 'True'
$py = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1218-836-0_26.1218.836.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
if (-not (Test-Path $py)) { throw 'The bundled Python runtime was not found.' }
if (-not (Test-Path '.venv\Scripts\python.exe')) { & $py -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe manage.py migrate
Write-Host 'Create the private store admin login. Keep the password secret.'
& .\.venv\Scripts\python.exe manage.py createsuperuser
Write-Host 'Setup finished. Run run-local.ps1 to open the website on this computer.'
