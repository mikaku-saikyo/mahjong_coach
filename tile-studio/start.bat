@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
:deps
".venv\Scripts\python.exe" -c "import cv2,numpy; assert cv2.__version__=='4.12.0' and numpy.__version__=='2.2.6'" >nul 2>&1
if not errorlevel 1 goto run
echo Installing packages for Tile Studio. The first launch needs internet.
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
:run
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Could not start. Check Python 3.12 x64, internet and folder permissions.
pause
exit /b 1
