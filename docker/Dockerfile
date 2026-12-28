FROM python:3.12-slim

# Outils nécessaires pour compiler le pilote MariaDB/MySQL (mysqlclient)
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc pkg-config default-libmysqlclient-dev git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src

# PyScada (installé en mode développement : le code monté depuis le Mac est utilisé)
COPY PyScada /src/PyScada
RUN pip install --no-cache-dir -e /src/PyScada mysqlclient

# Notre version du plugin MQTT, aussi en mode développement :
# chaque modification du code sur le Mac est prise en compte au redémarrage
COPY PyScada-MQTT /src/PyScada-MQTT
RUN pip install --no-cache-dir -e /src/PyScada-MQTT
