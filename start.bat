@echo off
rem Starts QDAT: the backend and the frontend each open in their own window,
rem and the browser opens once the frontend is ready. Double-click this file
rem or run "start.bat" from the QDAT folder. Close the two windows to stop.
setlocal
cd /d "%~dp0"

rem Use the virtual environment at the repo root, or the one in code\backend.
set "VENV="
if exist ".venv\Scripts\python.exe" set "VENV=%CD%\.venv"
if not defined VENV if exist "code\backend\.venv\Scripts\python.exe" set "VENV=%CD%\code\backend\.venv"
if not defined VENV (
  echo Creating a Python virtual environment in .venv ...
  rem Prefer a Python version that the pinned packages have ready-made builds for.
  for %%V in (3.12 3.13 3.11 3.10) do if not exist ".venv\Scripts\python.exe" py -%%V -m venv .venv >nul 2>nul
  if not exist ".venv\Scripts\python.exe" python -m venv .venv
  if not exist ".venv\Scripts\python.exe" (
    echo Could not create the virtual environment. Install Python 3.12 from https://www.python.org/downloads/ and try again.
    pause
    exit /b 1
  )
  set "VENV=%CD%\.venv"
)
set "PY=%VENV%\Scripts\python.exe"

rem The pinned packages (numpy 2.2.6 in particular) only come ready-built for
rem Python 3.10 to 3.13. On another version pip tries to compile them and fails.
"%PY%" -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)"
if errorlevel 1 goto :wrong_python

rem Install the backend packages only if one is missing.
"%PY%" -c "import fastapi, uvicorn, multipart, sentence_transformers, pysbd, pypdf, docx, numpy, sklearn" >nul 2>nul
if errorlevel 1 (
  echo Installing backend packages. The first time this takes a few minutes ...
  "%PY%" -m pip install --prefer-binary -r code\backend\requirements.txt || (pause & exit /b 1)
)

rem Install the frontend packages only if they are missing.
where npm >nul 2>nul || (
  echo npm was not found. Install Node.js 18 or newer and try again.
  pause
  exit /b 1
)
if not exist "code\frontend\node_modules" (
  echo Installing frontend packages ...
  pushd code\frontend
  call npm install || (popd & pause & exit /b 1)
  popd
)

echo Starting the backend at http://127.0.0.1:8000 ...
start "QDAT backend" /d "%CD%\code\backend" cmd /k ""%PY%" -m uvicorn app.main:app --reload"

echo Starting the frontend at http://localhost:5173 ...
start "QDAT frontend" /d "%CD%\code\frontend" cmd /k "npm run dev -- --port 5173 --strictPort --open"

echo QDAT is starting. Close the "QDAT backend" and "QDAT frontend" windows to stop it.
timeout /t 5 >nul
exit /b 0

:wrong_python
"%PY%" -c "import platform; print(platform.python_version())" > "%TEMP%\qdat-pyver.txt"
set /p PYVER=<"%TEMP%\qdat-pyver.txt"
del "%TEMP%\qdat-pyver.txt" >nul 2>nul
echo.
echo The virtual environment in %VENV% uses Python %PYVER%.
echo QDAT's packages need Python 3.10 to 3.13 (3.12 is recommended).
echo.
echo To fix it, install Python 3.12 from https://www.python.org/downloads/ if you
echo don't have it, close any window that is using the environment, then run:
echo.
echo     rmdir /s /q "%VENV%"
echo     py -3.12 -m venv .venv
echo.
echo and run start.bat again. It will install everything into the new environment.
echo.
pause
exit /b 1
