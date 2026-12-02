@echo off
setlocal
title LabTrack
cd /d "%~dp0"

echo.
echo  LabTrack: Laboratory Equipment Failure and Repair Information System
echo  ---------------------------------------------------------------------

if not exist ".env" (
  echo  .env is missing. Copy .env.example to .env and fill in the MySQL passwords.
  pause & exit /b 1
)

rem --- databases (installed as Windows services) -------------------------
sc query MySQL84 | find "RUNNING" >nul || (
  echo  Starting MySQL service...
  net start MySQL84 >nul 2>&1 || echo  Could not start MySQL84. Start it from services.msc, or run as administrator.
)
sc query MongoDB | find "RUNNING" >nul || (
  echo  Starting MongoDB service...
  net start MongoDB >nul 2>&1 || echo  MongoDB is not running. The app still works; notes, photos and NLP tags are hidden.
)

rem --- backend -----------------------------------------------------------
if not exist "backend\.venv\Scripts\python.exe" (
  echo  Creating Python environment, first run only...
  python -m venv backend\.venv || (echo  Python 3.11+ is required. & pause & exit /b 1)
  backend\.venv\Scripts\python.exe -m pip install --upgrade pip -q
  backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -q || (pause & exit /b 1)
)

backend\.venv\Scripts\python.exe scripts\setup_db.py --check >nul 2>&1
if errorlevel 1 (
  echo  Creating the database and loading sample data...
  backend\.venv\Scripts\python.exe scripts\setup_db.py || (pause & exit /b 1)
  backend\.venv\Scripts\python.exe scripts\seed.py || (pause & exit /b 1)
)

rem --- frontend ----------------------------------------------------------
if not exist "frontend\node_modules" (
  echo  Installing frontend packages, first run only...
  pushd frontend & call npm install --no-audit --no-fund & popd
)

echo  Starting API on http://127.0.0.1:8000 and the app on http://localhost:5173
start "LabTrack API" /min cmd /c "cd /d backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "LabTrack web" /min cmd /c "cd /d frontend && npm run dev"
timeout /t 4 /nobreak >nul
start "" http://localhost:5173
echo.
echo  LabTrack is running. Close the two minimised windows to stop it.
echo  Reset the data any time with:  backend\.venv\Scripts\python.exe scripts\seed.py --force
endlocal
