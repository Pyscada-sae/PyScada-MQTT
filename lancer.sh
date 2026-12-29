#!/bin/sh
set -e                 # s'arrête à la première erreur
cd "$(dirname "$0")"   # se place dans le dossier du projet

# 1. Python et les librairies de la passerelle (long seulement la première fois)
python3 -m venv .venv
.venv/bin/pip install -q -r passerelle/requirements.txt

# 2. PyScada, la base et le broker, en arrière-plan
docker compose -f docker/docker-compose.yml up --build -d

# 3. La passerelle, qui se connecte au capteur USB
.venv/bin/python passerelle/passerelle.py