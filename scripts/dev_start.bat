@echo off
cd /d "%~dp0.."
python -m pip install -r requirements.txt
set PYTHONPATH=%CD%
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
