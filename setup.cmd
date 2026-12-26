@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt || exit /b 1
.venv\Scripts\python -X utf8 fetch.py || exit /b 1
.venv\Scripts\python -X utf8 data.py || exit /b 1

