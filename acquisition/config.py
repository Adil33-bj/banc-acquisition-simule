"""Lecture et contrôle du fichier de campagne (JSON)."""

import json

# Zone que le robot peut atteindre (doit correspondre à robot_sim.cpp)
X_MAX_ROBOT = 200
Y_MAX_ROBOT = 100


def charger_config(chemin):
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def erreurs_config(config):
    """Renvoie la liste des problèmes du fichier de campagne, en clair.

    Liste vide = configuration correcte.
    """
    erreurs = []

    for cle in ["echantillon", "zone", "pas_mm", "robot", "dossier_resultats"]:
        if cle not in config:
            erreurs.append(f"Il manque le champ « {cle} » dans le fichier de campagne.")
    if erreurs:
        return erreurs

    zone = config["zone"]
    if zone["x_min"] >= zone["x_max"] or zone["y_min"] >= zone["y_max"]:
        erreurs.append("La zone est vide : x_min doit être < x_max et y_min < y_max.")
    if zone["x_min"] < 0 or zone["y_min"] < 0 or zone["x_max"] > X_MAX_ROBOT or zone["y_max"] > Y_MAX_ROBOT:
        erreurs.append(f"La zone sort de la portée du robot (0-{X_MAX_ROBOT} mm en x, 0-{Y_MAX_ROBOT} mm en y).")
    if config["pas_mm"] <= 0:
        erreurs.append("Le pas doit être positif.")

    return erreurs
