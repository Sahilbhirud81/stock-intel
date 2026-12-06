@echo off
rem Double-click to stop the Stock Intelligence app (the page at http://localhost:8501).
cd /d "%~dp0"
title Stock Intelligence - stopping
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\stop_app.ps1"
timeout /t 6 >nul
