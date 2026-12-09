@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Bitte zuerst Python von https://www.python.org installieren - Haken bei "Add to PATH" setzen. & pause & exit /b)
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
pause
