@echo off
rem Makes only the installer, from an app that build.bat already built in
rem build\dist\QDAT. Much faster than a full build. Needs Inno Setup 6 or 7
rem (https://jrsoftware.org/isinfo.php). If it is installed somewhere unusual,
rem set ISCC to the full path of ISCC.exe first, for example:
rem   set ISCC=D:\Tools\Inno Setup 7\ISCC.exe
rem Pass --no-pause to skip the final pause (build.bat does this).
setlocal
cd /d "%~dp0"
set "PAUSE_AT_END=1"
if /i "%~1"=="--no-pause" set "PAUSE_AT_END="

if not exist "build\dist\QDAT\QDAT.exe" (
  echo build\dist\QDAT\QDAT.exe is missing. Run build.bat first.
  goto :fail
)

rem Use ISCC if it is set and exists, otherwise look in the usual places.
if defined ISCC if not exist "%ISCC%" set "ISCC="
if not defined ISCC for %%V in (7 6) do (
  for %%R in ("%ProgramFiles%" "%ProgramFiles(x86)%" "%LOCALAPPDATA%\Programs") do (
    if not defined ISCC if exist "%%~R\Inno Setup %%V\ISCC.exe" set "ISCC=%%~R\Inno Setup %%V\ISCC.exe"
  )
)
if not defined ISCC for /f "delims=" %%P in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%P"
if not defined ISCC for %%V in (7 6) do (
  for %%K in (HKLM\SOFTWARE HKLM\SOFTWARE\WOW6432Node HKCU\SOFTWARE) do (
    if not defined ISCC for /f "tokens=2,*" %%A in ('reg query "%%K\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup %%V_is1" /v InstallLocation 2^>nul ^| find "InstallLocation"') do (
      if exist "%%~BISCC.exe" set "ISCC=%%~BISCC.exe"
      if exist "%%~B\ISCC.exe" set "ISCC=%%~B\ISCC.exe"
    )
  )
)
if not defined ISCC (
  echo Inno Setup was not found, so no installer was made.
  echo Install Inno Setup from https://jrsoftware.org/isinfo.php, or set ISCC to the
  echo full path of ISCC.exe, and run make-installer.bat again.
  goto :fail
)

echo Making the installer with %ISCC% ...
"%ISCC%" /Q installer.iss || (echo Inno Setup reported an error above. & goto :fail)
echo Installer: %CD%\build\installer\QDAT-Setup-0.1.0.exe
if defined PAUSE_AT_END pause
exit /b 0

:fail
if defined PAUSE_AT_END pause
exit /b 1
