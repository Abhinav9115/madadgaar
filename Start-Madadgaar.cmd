@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "MADAD_OPEN=1"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" run.py
) else if exist "%USERPROFILE%\anaconda3\python.exe" (
  "%USERPROFILE%\anaconda3\python.exe" run.py
) else (
  python run.py
)
if errorlevel 1 (
  echo See README.md for installation and troubleshooting.
  pause
)
endlocal