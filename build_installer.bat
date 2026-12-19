@echo off
title Build IDM Pro Installer
cd /d "%~dp0"
echo ==========================================
echo   Building IDM Pro installer
echo   (double-click build - no typing needed)
echo ==========================================
echo.

rem --- Find Python (only needed on the BUILD pc, not for users) ---
set "PY="
rem Prefer Python 3.12 (the version this project is prepared for);
rem fall back to any Python 3 if 3.12 is not installed.
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (
    echo Python was not found on this PC.
    echo Install Python 3.12 from python.org, tick "Add python.exe to PATH",
    echo then double-click this file again.
    pause
    exit /b 1
)

echo Using build Python:
%PY% --version
echo [1/5] Creating build environment...
if not exist ".venv-build\Scripts\python.exe" %PY% -m venv .venv-build
if errorlevel 1 goto :fail
call .venv-build\Scripts\activate.bat
if errorlevel 1 goto :fail

echo [2/5] Installing requirements into the build...
python -m pip install --upgrade pip
if errorlevel 1 goto :fail
python -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail

echo [3/5] Downloading aria2 + ffmpeg to bundle inside the app...
powershell -ExecutionPolicy Bypass -File build_vendor.ps1
if errorlevel 1 echo WARNING: vendor download failed - app will still build, direct downloads may be slower.

if exist "private_api.json" (
    echo WARNING: private_api.json found - this will be a PERSONAL build
    echo with your api_id/api_hash inside. Do NOT share this installer.
)
echo [4/5] Building the app (PyInstaller)...
python -m PyInstaller --noconfirm --clean IDMPro.spec
if errorlevel 1 goto :fail
if not exist "dist\IDMPro\IDMPro.exe" goto :fail

echo [5/5] Building the installer (Inno Setup)...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo Inno Setup not found - installing it with winget...
    where winget >nul 2>&1 && winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
    if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
    if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)
if not defined ISCC (
    echo.
    echo App built OK: dist\IDMPro\IDMPro.exe
    echo Inno Setup could not be found/installed, so no Setup.exe yet.
    echo Install "Inno Setup" from jrsoftware.org, then run this file again.
    pause
    exit /b 1
)
"%ISCC%" installer.iss
if errorlevel 1 goto :fail

echo.
echo ==========================================
echo   DONE: Output\IDMPro-Setup.exe
echo   That single file is the installer.
echo   Users need nothing else installed.
echo ==========================================
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. Read the error above, fix it, and run again.
pause
exit /b 1
