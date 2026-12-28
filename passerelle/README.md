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

Format actuel : une valeur par topic, `sae/mesh/<id du capteur>/<grandeur>`.

## Note

Version de démonstration (décembre 2026)