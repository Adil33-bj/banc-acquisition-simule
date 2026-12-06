"""Client TCP qui envoie les ordres au robot et lit ses réponses."""

import socket
import time


class ErreurRobot(Exception):
    """Le robot a répondu par une erreur ("ERR ...")."""


class RobotClient:
    def __init__(self, hote, port, delai_max=5.0):
        self.hote = hote
        self.port = port
        self.delai_max = delai_max  # secondes avant d'abandonner une réponse
        self.sock = None
        self.lecteur = None
        self.nb_erreurs_recuperees = 0

    def connecter(self, essais=3):
        """Se connecte au robot, en réessayant si besoin."""
        for essai in range(1, essais + 1):
            try:
                self.sock = socket.create_connection((self.hote, self.port), timeout=self.delai_max)
                self.lecteur = self.sock.makefile("r")
                return
            except OSError:
                if essai == essais:
                    raise ConnectionError(
                        f"Impossible de joindre le robot sur {self.hote}:{self.port}. "
                        "Vérifiez qu'il est allumé et que le programme robot_sim tourne."
                    )
                time.sleep(1)

    def envoyer(self, commande):
        """Envoie une commande et renvoie la réponse du robot."""
        self.sock.sendall((commande + "\n").encode())
        reponse = self.lecteur.readline().strip()
        if reponse == "":
            raise ConnectionError("Le robot a fermé la connexion.")
        if reponse.startswith("ERR"):
            raise ErreurRobot(reponse[4:])
        return reponse

    def envoyer_avec_reessais(self, commande, essais=5):
        """Comme envoyer(), mais réessaie en cas de panne moteur ou de coupure."""
        for essai in range(1, essais + 1):
            try:
                return self.envoyer(commande)
            except ErreurRobot as erreur:
                if str(erreur) == "hors_limites":
                    raise  # inutile de réessayer : la position est impossible
                if essai == essais:
                    raise
                self.nb_erreurs_recuperees += 1
            except (ConnectionError, socket.timeout):
                if essai == essais:
                    raise
                self.nb_erreurs_recuperees += 1
                self.fermer()
                self.connecter()

    def deplacer(self, x, y):
        """Déplace le robot en (x, y) et renvoie la position réellement atteinte."""
        reponse = self.envoyer_avec_reessais(f"MOVE {x:.1f} {y:.1f}")  # "OK 12.0 30.0"
        _, x_atteint, y_atteint = reponse.split()
        return float(x_atteint), float(y_atteint)

    def origine(self):
        return self.envoyer_avec_reessais("HOME")

    def statut(self):
        """Renvoie (etat, x, y)."""
        _, etat, x, y = self.envoyer("STATUS").split()
        return etat, float(x), float(y)

    def fermer(self):
        if self.sock is not None:
            try:
                self.sock.sendall(b"QUIT\n")
            except OSError:
                pass
            self.sock.close()
            self.sock = None
