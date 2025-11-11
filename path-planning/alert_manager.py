import json
import time
import logging
from queue import PriorityQueue
from pygame import mixer

# Charger la configuration des alertes
with open("Alerts_config.json", "r", encoding="utf-8") as f:
    Alerts = json.load(f)

Alert_priority = Alerts["ALERTS"]
Alert_son = Alerts["SONS"]

# Initialiser le journal
logging.basicConfig(
    filename="alerts.log",
    level=logging.DEBUG,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8"
)

# Initialiser le mixer audio
mixer.init()

# Classe Alerte
class Alerte:
    def __init__(self, nom, priority, horodatage, son):
        self.nom = nom
        self.priority = priority
        self.horodatage = horodatage
        self.son = son

    def __lt__(self, other):
        return self.priority < other.priority

# File de priorité et état courant
alertQueue = PriorityQueue()
current_alert = None
current_channel = None

# Fonction de journalisation
def journaliser(alerte):
    if alerte.priority == 1:
        logging.critical(f"Alerte : {alerte.nom} | Priorité : {alerte.priority} | Son : {alerte.son}")
    elif alerte.priority == 2:
        logging.warning(f"Alerte : {alerte.nom} | Priorité : {alerte.priority} | Son : {alerte.son}")
    else:
        logging.info(f"Alerte : {alerte.nom} | Priorité : {alerte.priority} | Son : {alerte.son}")

    with open("journal_alert.txt", "a", encoding="utf-8") as j:
        j.write(f"{alerte.horodatage} | Alerte : {alerte.nom} | Priorité : {alerte.priority} | Son : {alerte.son}\n")

# Fonction principale à appeler depuis print_map.py
def declencher_alerte(nom):
    global current_alert, current_channel

    if nom not in Alert_priority:
        print(f"[!] Alerte inconnue : {nom}")
        return

    priority = Alert_priority[nom]
    horodatage = time.strftime("%Y-%m-%d %H:%M:%S")
    son = Alert_son[nom]
    alerte = Alerte(nom, priority, horodatage, son)

    alertQueue.put(alerte)
    new_alerte = alertQueue.get()
    print(f"[ALERTE] {new_alerte.nom} (Priorité {new_alerte.priority})")

    chemin = f"waves/{new_alerte.son}"
    notif_path = "waves/notif.wav"
    sound = mixer.Sound(chemin)

    journaliser(new_alerte)

    if current_alert:
        if new_alerte.priority < current_alert.priority:
            if current_channel and current_channel.get_busy():
                current_channel.stop()
        elif new_alerte.priority >= current_alert.priority:
            if current_channel and current_channel.get_busy():
                notif_sound = mixer.Sound(notif_path)
                channel = mixer.find_channel()
                if channel:
                    channel.play(notif_sound)
                return

    current_alert = new_alerte
    current_channel = mixer.find_channel()
    if current_channel:
        current_channel.play(sound, loops=2)
