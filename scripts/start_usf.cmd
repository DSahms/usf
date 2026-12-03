@echo off
rem Double-click launcher: starts the admin web shell on 127.0.0.1 and opens it.
cd /d %~dp0..
start "usf-web" .venv\Scripts\python.exe -m usf.web.serve
timeout /t 3 /nobreak >nul
start http://127.0.0.1:8000/
