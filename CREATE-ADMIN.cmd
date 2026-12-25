@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" manage.py createsuperuser
echo.
echo Admin login setup finished. You can close this window.
pause
