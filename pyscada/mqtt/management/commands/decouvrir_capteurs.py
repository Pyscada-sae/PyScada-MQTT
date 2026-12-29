"""Écoute le broker et crée dans PyScada les variables des capteurs qui apparaissent."""
import json

import paho.mqtt.client as mqtt
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from pyscada.models import Device, Unit, Variable
from pyscada.mqtt import PROTOCOL_ID
from pyscada.mqtt.models import MQTTBroker, MQTTVariable

ADRESSE_BROKER = "mqtt"  # nom du service dans docker-compose.yml
UNITES = {"batterie": "%", "tension": "V", "temperature": "°C", "luminosite": "lux", "signal": "dB"}


def trouver_broker():
    """Renvoie la fiche du broker dans PyScada, et la crée si elle n'existe pas."""
    fiche = MQTTBroker.objects.first()
    if fiche is None:
        device = Device.objects.create(
            short_name="Broker MQTT", description="Mosquitto", protocol_id=PROTOCOL_ID
        )
        fiche = MQTTBroker.objects.create(mqtt_broker=device, address=ADRESSE_BROKER)
    return fiche.mqtt_broker


def lister_mesures(message, debut=""):
    """{"batterie": 87, "position": {"latitude": 43.4}} -> ["batterie", "position.latitude"]"""
    chemins = []
    for cle, valeur in message.items():
        if isinstance(valeur, dict):
            chemins += lister_mesures(valeur, f"{debut}{cle}.")
        elif isinstance(valeur, (int, float)):  # PyScada n'enregistre que des nombres
            chemins.append(debut + cle)
    return chemins


def creer_variable(topic, chemin):
    """Crée la variable de cette mesure, sauf si elle existe déjà."""
    if MQTTVariable.objects.filter(topic=topic, topic_parser=f"json:{chemin}").exists():
        return
    capteur = topic.split("/")[-1].strip("!")
    symbole = UNITES.get(chemin, "")
    unite = Unit.objects.filter(unit=symbole).first() or Unit.objects.create(unit=symbole)
    variable = Variable.objects.create(
        name=f"{capteur}_{chemin.replace('.', '_')}",
        description=f"{chemin} du capteur {capteur}",
        device=trouver_broker(),
        unit=unite,
    )
    MQTTVariable.objects.create(mqtt_variable=variable, topic=topic, topic_parser=f"json:{chemin}")
    print(f"Variable créée : {variable.name}", flush=True)


def on_connect(client, userdata, flags, reason_code, properties):
    client.subscribe("sae/mesh/+")  # + = n'importe quel capteur


def on_message(client, userdata, msg):
    close_old_connections()  # évite une connexion à la base expirée
    try:
        message = json.loads(msg.payload)
    except ValueError:
        return  # ce n'est pas du JSON
    if isinstance(message, dict):
        for chemin in lister_mesures(message):
            creer_variable(msg.topic, chemin)


class Command(BaseCommand):
    help = "Crée automatiquement les variables des capteurs vus sur le broker"

    def add_arguments(self, parser):
        parser.add_argument("--broker", default=ADRESSE_BROKER)

    def handle(self, *args, **options):
        trouver_broker()
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = on_connect
        client.on_message = on_message
        client.connect_async(options["broker"], 1883)
        client.loop_forever(retry_first_connection=True)