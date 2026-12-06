"""Écoute en UDP l'état que le robot envoie toutes les 200 ms."""

import socket
import threading
import time


class SuiviRobot:
    def __init__(self, port):
        self.port = port
        self.dernier_etat = None  # par exemple ("PRET", 12.0, 30.0)
        self.heure_dernier_message = 0.0
        self.en_marche = False

    def demarrer(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", self.port))
        self.sock.settimeout(0.5)
        self.en_marche = True
        self.fil = threading.Thread(target=self._ecouter, daemon=True)
        self.fil.start()

    def _ecouter(self):
        while self.en_marche:
            try:
                message, _ = self.sock.recvfrom(1024)
            except socket.timeout:
                continue
            morceaux = message.decode().split()  # "ETAT PRET 12.0 30.0"
            if len(morceaux) == 4 and morceaux[0] == "ETAT":
                self.dernier_etat = (morceaux[1], float(morceaux[2]), float(morceaux[3]))
                self.heure_dernier_message = time.time()

    def robot_vivant(self, delai=1.0):
        """Vrai si le robot a donné des nouvelles il y a moins de `delai` secondes."""
        return time.time() - self.heure_dernier_message < delai

    def attendre_premier_message(self, delai=2.0):
        fin = time.time() + delai
        while time.time() < fin:
            if self.dernier_etat is not None:
                return True
            time.sleep(0.05)
        return False

    def arreter(self):
        self.en_marche = False
        self.fil.join()
        self.sock.close()
