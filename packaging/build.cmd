@echo off
setlocal
cd /d "%~dp0.."
for /f "tokens=1,* delims==" %%i in ('findstr /b "home" .venv\pyvenv.cfg') do set "HEXLAB_BASE=%%j"
set "HEXLAB_BASE=%HEXLAB_BASE:~1%"
set "HEXLAB_MODELS=%USERPROFILE%\.paddlex\official_models"
if not defined ISCC set "ISCC=%CD%\.tools\inno\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
"%ISCC%" /Qp %1 packaging\HexLab.iss
exit /b %errorlevel%
