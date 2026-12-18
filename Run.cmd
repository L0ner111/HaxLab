@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
 echo HexLab: missing .venv - please use the installer.
 pause
 exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -E -s bootstrap.py
exit /b
