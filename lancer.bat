@echo off
cd /d "%~dp0"
py -m venv .venv
.venv\Scripts\pip install -q -r passerelle\requirements.txt
docker compose -f docker\docker-compose.yml up --build -d
.venv\Scripts\python passerelle\passerelle.py
pause