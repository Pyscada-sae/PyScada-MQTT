#!/usr/bin/env python3
r"""
Récupère les données des capteurs Meshtastic et les publie en MQTT.

Chaîne : capteurs T1000-E --LoRa--> tracker USB --> ce script --MQTT--> Mosquitto --> PyScada

Toutes les mesures d'un capteur sont publiées dans un seul message JSON, sur :
    sae/mesh/<id_capteur>      ex : sae/mesh/!a1b2c3d4  ->  {"batterie": 87, "temperature": 21.5, "actif": 1}

"actif" vaut 1 si le capteur a envoyé un message il y a moins de DELAI_INACTIF, sinon 0.

Detail contenu packet : 
packet = {
    # ---------- L'ENVELOPPE : qui, vers qui, comment c'est arrivé ----------
    "from": 2712847316,          # numéro de l'expéditeur
    "fromId": "!a1b2c3d4",       # le même numéro, au format Meshtastic
    "to": 4294967295,            # numéro du destinataire (4294967295 = tout le monde)
    "toId": "^all",              # "^all" = message envoyé à tout le monde
    "id": 123456789,             # numéro unique du message
    "rxTime": 1764150000,        # heure de réception (secondes depuis 1970)
    "rxSnr": 7.5,                # netteté du signal (plus c'est grand, mieux c'est)
    "rxRssi": -95,               # force du signal (plus c'est proche de 0, mieux c'est)
    "hopLimit": 3,               # relais encore autorisés
    "hopStart": 3,               # relais autorisés au départ
    "channel": 0,                # numéro du canal radio

    # ---------- LE CONTENU ----------
    "decoded": {
        "portnum": "TELEMETRY_APP",   # le TYPE de message : ici une télémétrie
        "payload": b"\x0d\x...",      # le contenu brut en binaire (illisible)
        "telemetry": {                # le contenu décodé par la bibliothèque
            ...                       # voir ci-dessous
        }
    },

Detail contenu telemetry : 
"telemetry": {
    "time": 1764150000,              # heure de la mesure
    "deviceMetrics": {
        "batteryLevel": 87,          # batterie en %
        "voltage": 4.1,              # tension de la batterie en volts
        "channelUtilization": 3.2,   # % du temps où le canal radio est occupé
        "airUtilTx": 0.5,            # % du temps où CE capteur émet
        "uptimeSeconds": 3600        # depuis combien de temps il est allumé (en s)
    }
}

"telemetry": {
    "time": 1764150000,
    "environmentMetrics": {
        "temperature": 21.5,         # température en °C
        "lux": 320.0                 # luminosité en lux
    }
}
Lancement :
    python passerelle_simple.py --port 	/dev/cu.usbmodem11401 --broker localhost --intervalle 30
"""
import argparse
import json
import time
from datetime import datetime

import meshtastic.serial_interface
import paho.mqtt.client as mqtt
from pubsub import pub

PREFIXE = "sae/mesh"

# Nom de la valeur chez Meshtastic  ->  nom de la fin du topic MQTT
GRANDEURS = {
    "batteryLevel": "batterie",      # %
    "voltage": "tension",            # V
    "temperature": "temperature",    # °C
    "lux": "luminosite",             # lux
}

# Nom de chaque capteur, d'après la couleur de sa pastille
NOMS = {
    "!a840c430": "Capteur Orange",
    "!a4dda2b0": "Capteur Jaune",
    "!66bbda38": "Capteur Bleu",
}

# au-delà de ce délai sans message, un capteur est considéré inactif
DELAI_INACTIF = 5 * 60  # secondes
derniere_reception = {}  # capteur -> heure de son dernier message

mesures = {}              # dernières mesures connues de chaque capteur
client = None             # connexion au broker MQTT
iface = None              # connexion au tracker USB
connexion_perdue = False  # passe à True si le tracker est débranché


def heure():
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


# ------------------------------------------------------------ connexion au broker
def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[{heure()}] Connecté au broker")


def on_disconnect(client, userdata, flags, reason_code, properties):
    print(f"[{heure()}] Déconnecté du broker")


def connecter_broker(adresse):
    """Se connecte au broker. Tant qu'il ne répond pas, réessaie toutes les 5 s."""
    global client
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    while True:
        try:
            client.connect(adresse, 1883)  # 1883 = port par défaut de Mosquitto
            break
        except Exception as e:
            print(f"[{heure()}] Broker injoignable ({e}), nouvel essai dans 5 s")
            time.sleep(5)
    # loop_start : paho tourne en arrière-plan ET se reconnecte tout seul si le broker tombe
    client.loop_start()


# ------------------------------------------------------------ connexion au tracker
def connecter_tracker(port):
    """Se connecte au tracker en USB. Tant qu'il est absent, réessaie toutes les 10 s."""
    global iface, connexion_perdue
    while True:
        try:
            # timeout=30 : on attend une réponse 30 s maximum (300 s par défaut)
            iface = meshtastic.serial_interface.SerialInterface(devPath=port, timeout=30)
            connexion_perdue = False
            mon_id = iface.getMyNodeInfo()["user"]["id"]
            print(f"[{heure()}] Tracker USB connecté : {nom_capteur(mon_id)} ({mon_id})")
            return
        except Exception as e:
            print(f"[{heure()}] Tracker introuvable sur {port} ({e}), nouvel essai dans 10 s")
            time.sleep(10)


def fermer_tracker():
    global iface
    ancien = iface
    iface = None  # on oublie l'ancienne connexion AVANT de la fermer (voir on_connexion_perdue)
    if ancien:
        try:
            ancien.close()
        except Exception:
            pass  # la liaison était déjà coupée : rien à fermer


def on_connexion_perdue(interface):
    """Appelée par meshtastic quand la liaison USB est coupée (câble débranché...)."""
    global connexion_perdue
    if interface is iface:  # on ignore une connexion qu'on a fermée nous-mêmes
        connexion_perdue = True
        print(f"[{heure()}] Tracker déconnecté ! Reconnexion au prochain tour")
 

# ------------------------------------------------------------ réception des mesures
def nom_capteur(capteur):
    """Nom du capteur (ex : "Capteur Orange"), ou son identifiant s'il n'est pas dans NOMS."""
    return NOMS.get(capteur, capteur)


def publier(capteur):
    """Envoie toutes les mesures connues du capteur dans un seul message JSON."""
    topic = f"{PREFIXE}/{capteur}"
    message = json.dumps(mesures[capteur])
    client.publish(topic, message, qos=1, retain=True)
    print(f"[{heure()}] {nom_capteur(capteur)} : {topic} -> {message}")


def on_receive(packet, interface):
    # Qui a envoyé ? (si le nom manque, on le fabrique à partir du numéro)
    capteur = packet.get("fromId") or f"!{packet['from']:08x}"
    derniere_reception[capteur] = time.time()
    mesures.setdefault(capteur, {})["actif"] = 1  # il vient de parler : il est actif

    decoded = packet.get("decoded", {})
    telemetrie = decoded.get("telemetry", {})
    position = decoded.get("position", {})
    recu = {}
    for bloc in (telemetrie.get("deviceMetrics", {}), telemetrie.get("environmentMetrics", {})):
        for cle, valeur in bloc.items():
            if cle in GRANDEURS:
                recu[GRANDEURS[cle]] = valeur
    if "latitude" in position and "longitude" in position:
        recu["position"] = {"latitude": position["latitude"], "longitude": position["longitude"]}

    if recu:
        # on complète les mesures déjà connues de ce capteur, puis on envoie le tout
        mesures.setdefault(capteur, {}).update(recu)
        publier(capteur)


# ------------------------------------------------------------ présence des capteurs
def publier_etats():
    """Envoie pour chaque capteur s'il est actif (1) ou non (0)."""
    maintenant = time.time()
    for capteur, heure_msg in list(derniere_reception.items()):
        actif = 1 if maintenant - heure_msg < DELAI_INACTIF else 0
        mesures.setdefault(capteur, {})["actif"] = actif
        publier(capteur)


# ------------------------------------------------------------ demande des mesures
def demander_mesures():
    """Demande leurs mesures à chaque capteur du réseau (sauf au tracker USB)."""
    mon_id = iface.getMyNodeInfo()["user"]["id"]
    for node in list(iface.nodes.values()):
        capteur = node.get("user", {}).get("id")
        if not capteur or capteur == mon_id:
            continue
        for type_mesure in ("device_metrics", "environment_metrics"):
            try:
                iface.sendTelemetry(destinationId=capteur, wantResponse=True,
                                    telemetryType=type_mesure)
            except Exception as e:
                # le capteur n'a pas répondu (éteint, hors de portée...) : on passe au suivant
                print(f"[{heure()}] Pas de réponse de {nom_capteur(capteur)} ({capteur}) : {e}")

 
# ------------------------------------------------------------ programme principal
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", default=None, help="port USB du tracker (trouvé tout seul si absent)")
    p.add_argument("--broker", default="localhost", help="adresse du broker MQTT")
    p.add_argument("--intervalle", type=int, default=60, help="secondes entre deux demandes de mesures")
    args = p.parse_args()

    # les "sonnettes" : meshtastic appellera ces fonctions tout seul
    pub.subscribe(on_receive, "meshtastic.receive")
    pub.subscribe(on_connexion_perdue, "meshtastic.connection.lost")

    try:
        connecter_broker(args.broker)
        connecter_tracker(args.port)
        while True:
            if connexion_perdue:
                fermer_tracker()
                connecter_tracker(args.port)
            try:
                demander_mesures()
            except Exception as e:
                print(f"[{heure()}] Erreur pendant la demande des mesures : {e}")
            publier_etats()
            time.sleep(args.intervalle)
    except KeyboardInterrupt:
        print("Arrêt.")
    finally:
        fermer_tracker()
        if client:
            client.disconnect()
            client.loop_stop()


if __name__ == "__main__":
    main()