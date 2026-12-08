@echo off
rem Builds the Windows version of QDAT for the client:
rem   build\dist\QDAT\QDAT.exe        the app folder (runs without installing)
rem   build\QDAT-windows.zip          that folder zipped, to hand over as is
rem   build\installer\QDAT-Setup-*.exe  an installer, if Inno Setup 6 or 7 is installed
rem To remake only the installer later, run make-installer.bat.
rem
rem Needs Python 3.12 (the "py" launcher), Node.js 18+, and an internet
rem connection for the first build. Run it from anywhere: double-click it, or
rem   packaging\build.bat
rem It only writes inside the packaging folder (plus code\frontend\node_modules
rem if the frontend packages were never installed).
setlocal
cd /d "%~dp0"
set "PACKAGING=%CD%"
set "BUILD=%PACKAGING%\build"

echo [1/6] Python build environment
if not exist ".build-venv\Scripts\python.exe" (
  py -3.12 -m venv .build-venv || goto :need_python
)
set "PY=%PACKAGING%\.build-venv\Scripts\python.exe"
"%PY%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" || goto :need_python

echo [2/6] Backend packages and PyInstaller (the first time this downloads about 1 GB)
"%PY%" -m pip install --upgrade pip >nul
"%PY%" -m pip install --prefer-binary -r ..\code\backend\requirements.txt "pyinstaller>=6.10" || goto :failed

echo [3/6] Embedding model, bundled so QDAT works offline
set "HF_HOME=%BUILD%\hf"
"%PY%" -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')" || goto :failed
set "HF_HOME="

echo [4/6] Frontend
where npm >nul 2>nul || goto :need_node
pushd ..\code\frontend
if not exist node_modules (
  call npm install || (popd & goto :failed)
)
call npx vite build --config ..\..\packaging\vite.packaging.config.mjs || (popd & goto :failed)
popd

echo [5/6] Packaging the app (takes a few minutes)
"%PY%" -m PyInstaller qdat.spec --noconfirm --clean --distpath "%BUILD%\dist" --workpath "%BUILD%\work" || goto :failed

echo [6/6] Installer and zip
call make-installer.bat --no-pause
if errorlevel 1 echo The zip below still works on its own.
if exist "%BUILD%\QDAT-windows.zip" del "%BUILD%\QDAT-windows.zip"
rem tar ships with Windows 10 and 11; it is much faster than Compress-Archive.
tar -a -c -f "%BUILD%\QDAT-windows.zip" -C "%BUILD%\dist" QDAT || goto :failed

echo.
echo Done.
echo   App folder: %BUILD%\dist\QDAT  (double-click QDAT.exe to test it)
echo   Zip:        %BUILD%\QDAT-windows.zip
pause
exit /b 0

:need_python
echo Python 3.12 is needed to build QDAT. Install it from https://www.python.org/downloads/
echo (tick "py launcher"), delete the packaging\.build-venv folder if it exists, and run this again.
pause
exit /b 1

:need_node
echo npm was not found. Install Node.js 18 or newer from https://nodejs.org and run this again.
pause
exit /b 1

:failed
echo.
echo The build stopped because the step above failed. The messages above say why.
pause
exit /b 1
