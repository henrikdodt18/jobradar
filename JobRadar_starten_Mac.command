#!/bin/bash
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Bitte zuerst Python von python.org installieren."; read; exit 1; }
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
