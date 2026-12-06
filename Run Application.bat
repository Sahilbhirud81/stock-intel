@echo off
rem Double-click to start Stock Intelligence.
rem Rebuilds the HTML dashboard, starts the app and opens both in the browser.
rem On a machine where the project was copied or cloned, the first run also installs what the app needs.
setlocal
cd /d "%~dp0"
title Stock Intelligence - starting

set "VENV_PY=.venv\Scripts\python.exe"
set "NEED_SETUP="
if not exist "%VENV_PY%" set "NEED_SETUP=1"
if not defined NEED_SETUP (
    "%VENV_PY%" -c "import streamlit, pandas, pyarrow, xlsxwriter" >nul 2>nul
    if errorlevel 1 set "NEED_SETUP=1"
)

if defined NEED_SETUP (
    echo First run on this machine: installing what the app needs. This takes a few minutes.
    set "BASE_PY="
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "BASE_PY=py -3"
    if not defined BASE_PY (
        python --version >nul 2>nul
        if not errorlevel 1 set "BASE_PY=python"
    )
)
if defined NEED_SETUP if not defined BASE_PY (
    echo.
    echo Python was not found on this machine.
    echo Install Python 3.11 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during the install. Then run this file again.
    echo.
    pause
    exit /b 1
)
if defined NEED_SETUP (
    %BASE_PY% -m venv --clear .venv
    if errorlevel 1 (
        echo Could not create the Python environment.
        pause
        exit /b 1
    )
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo Installing the packages failed. Check the internet connection and run this file again.
        pause
        exit /b 1
    )
)

powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\start_app.ps1"
if errorlevel 1 (
    echo.
    echo Something went wrong while starting. The messages above say what.
    pause
    exit /b 1
)
echo.
echo To stop the app, double-click "Stop Application.bat".
timeout /t 8 >nul
endlocal
