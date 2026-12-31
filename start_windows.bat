@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || (echo Install Python 3.12 and add it to PATH. & pause & exit /b 1)
where npm >nul 2>&1 || (echo Install Node.js 22 or newer. & pause & exit /b 1)
cd backend
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python manage.py migrate
if errorlevel 1 goto fail
.venv\Scripts\python manage.py seed_demo
if errorlevel 1 goto fail
cd ..\frontend
call npm ci
if errorlevel 1 goto fail
cd ..
start "TransitPulse Django" cmd /k "cd /d ""%~dp0backend"" && .venv\Scripts\python manage.py runserver"
start "TransitPulse React" cmd /k "cd /d ""%~dp0frontend"" && npm run dev"
echo Open http://localhost:5173 after both servers start.
echo Username: demo
echo Password: TransitPulse@2026
pause
exit /b 0
:fail
echo Setup failed. Review the error above.
pause
exit /b 1
