# Passerelle Meshtastic → MQTT

Programme qui tourne sur le PC où le tracker Meshtastic est branché en USB.
Il demande leurs mesures aux capteurs du réseau maillé et les publie sur le broker MQTT,
où le plugin PyScada-MQTT les récupère.

## Installation

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Lancement

```
python passerelle.py --port /dev/cu.usbmodemXXXX --broker localhost --intervalle 30
```

Format actuel : un message JSON par capteur, sur `sae/mesh/<id du capteur>`.
Exemple : `{"batterie": 87, "temperature": 21.5}`

Dans PyScada, chaque variable choisit sa valeur avec `topic_parser`, par exemple `json:batterie`.

## Note

Version de démonstration (décembre 2026)