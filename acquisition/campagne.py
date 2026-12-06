"""Une campagne de mesure : vérifier, scanner la plaque point par point, enregistrer.

Utilisation en ligne de commande :
    uv run python -m acquisition.campagne config/campagne_exemple.json
"""

import csv
import json
import os
import sys
import time
from datetime import datetime

import matplotlib

matplotlib.use("Agg")  # on enregistre l'image sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np

from acquisition import capteur
from acquisition.config import charger_config, erreurs_config
from acquisition.robot_client import RobotClient
from acquisition.suivi_udp import SuiviRobot


def trajectoire_serpentin(zone, pas):
    """Liste des points à mesurer, en aller-retour (comme une tondeuse).

    Chaque point est (i, j, x, y) : i = numéro de ligne, j = numéro de colonne.
    L'aller-retour évite de revenir au début de chaque ligne : on gagne du temps.
    """
    xs = np.arange(zone["x_min"], zone["x_max"] + pas / 2, pas)
    ys = np.arange(zone["y_min"], zone["y_max"] + pas / 2, pas)
    points = []
    for i, y in enumerate(ys):
        colonnes = range(len(xs)) if i % 2 == 0 else reversed(range(len(xs)))
        for j in colonnes:
            points.append((i, j, float(xs[j]), float(y)))
    return points, xs, ys


def verifier_avant_campagne(config):
    """Contrôles avant de lancer, pour un utilisateur non expert.

    Renvoie la liste des problèmes (vide = on peut lancer).
    """
    problemes = erreurs_config(config)
    if problemes:
        return problemes

    robot = config["robot"]
    client = RobotClient(robot["hote"], robot["port_tcp"], delai_max=2.0)
    try:
        client.connecter(essais=1)
        etat, _, _ = client.statut()
        if etat != "PRET":
            problemes.append(f"Le robot n'est pas prêt (état : {etat}).")
    except ConnectionError as erreur:
        problemes.append(str(erreur))
    except TimeoutError:
        problemes.append(
            f"Un programme répond sur le port {robot['port_tcp']}, mais ce n'est pas le robot "
            "(aucune réponse à STATUS). Vérifiez le port dans le fichier de campagne."
        )
    finally:
        client.fermer()

    try:
        os.makedirs(config["dossier_resultats"], exist_ok=True)
        test = os.path.join(config["dossier_resultats"], ".test_ecriture")
        open(test, "w").close()
        os.remove(test)
    except OSError:
        problemes.append(f"Impossible d'écrire dans le dossier « {config['dossier_resultats']} ».")

    return problemes


def lancer_campagne(config, journal=print, progression=None):
    """Scanne la zone et enregistre les résultats. Renvoie le dossier créé."""
    robot = config["robot"]
    points, xs, ys = trajectoire_serpentin(config["zone"], config["pas_mm"])
    mesures = np.full((len(ys), len(xs)), np.nan)

    suivi = SuiviRobot(robot["port_udp"])
    suivi.demarrer()
    client = RobotClient(robot["hote"], robot["port_tcp"])
    debut = time.time()

    try:
        client.connecter()
        if not suivi.attendre_premier_message():
            raise RuntimeError("Aucun message d'état UDP reçu : le robot ne donne pas de nouvelles.")

        journal(f"Campagne « {config['echantillon']} » : {len(points)} points à mesurer.")
        client.origine()

        for numero, (i, j, x, y) in enumerate(points, start=1):
            if not suivi.robot_vivant():
                raise RuntimeError("Le robot ne donne plus de nouvelles en UDP : campagne arrêtée.")
            x_reel, y_reel = client.deplacer(x, y)
            mesures[i, j] = capteur.mesurer(x_reel, y_reel)
            if progression:
                progression(numero, len(points))

        client.origine()
    finally:
        client.fermer()
        suivi.arreter()

    duree = time.time() - debut
    dossier = enregistrer(config, xs, ys, mesures, duree, client.nb_erreurs_recuperees)
    journal(f"Terminé en {duree:.1f} s ({client.nb_erreurs_recuperees} erreurs récupérées).")
    journal(f"Résultats dans : {dossier}")
    return dossier


def enregistrer(config, xs, ys, mesures, duree, nb_erreurs):
    """Écrit les mesures (CSV), les métadonnées (JSON) et l'image C-scan (PNG)."""
    horodatage = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dossier = os.path.join(config["dossier_resultats"], f"{config['echantillon']}_{horodatage}")
    os.makedirs(dossier)

    with open(os.path.join(dossier, "mesures.csv"), "w", newline="") as fichier:
        ecrivain = csv.writer(fichier)
        ecrivain.writerow(["x_mm", "y_mm", "signal"])
        for i, y in enumerate(ys):
            for j, x in enumerate(xs):
                ecrivain.writerow([x, y, round(mesures[i, j], 4)])

    metadonnees = {
        "echantillon": config["echantillon"],
        "date": horodatage,
        "zone_mm": config["zone"],
        "pas_mm": config["pas_mm"],
        "nb_points": int(mesures.size),
        "duree_s": round(duree, 1),
        "erreurs_robot_recuperees": nb_erreurs,
    }
    with open(os.path.join(dossier, "metadonnees.json"), "w", encoding="utf-8") as fichier:
        json.dump(metadonnees, fichier, indent=2, ensure_ascii=False)

    # Image C-scan : vue de dessus de la plaque, le défaut apparaît en sombre
    figure, axe = plt.subplots(figsize=(8, 4.5))
    image = axe.imshow(
        mesures,
        origin="lower",
        extent=[xs[0], xs[-1], ys[0], ys[-1]],
        cmap="viridis",
        vmin=0.3,
        vmax=1.1,
    )
    figure.colorbar(image, label="signal reçu")
    axe.set_xlabel("x (mm)")
    axe.set_ylabel("y (mm)")
    axe.set_title(f"C-scan – {config['echantillon']}")
    figure.tight_layout()
    figure.savefig(os.path.join(dossier, "cscan.png"), dpi=120)
    plt.close(figure)

    return dossier


if __name__ == "__main__":
    chemin = sys.argv[1] if len(sys.argv) > 1 else "config/campagne_exemple.json"
    config = charger_config(chemin)

    problemes = verifier_avant_campagne(config)
    if problemes:
        print("La campagne ne peut pas démarrer :")
        for probleme in problemes:
            print(" -", probleme)
        sys.exit(1)

    lancer_campagne(config)
