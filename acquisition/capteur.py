"""Capteur simulé : il mesure une plaque qui contient des défauts cachés.

Sur une zone saine, le signal vaut environ 1.
Au-dessus d'un défaut, le signal est plus faible (l'onde est en partie bloquée).
On ajoute un peu de bruit pour que ce soit réaliste.
"""

import numpy as np

# Les défauts cachés dans la plaque (positions en mm)
DEFAUTS = [
    {"type": "trou", "x": 30, "y": 20, "rayon": 6, "perte": 0.6},
    {"type": "fissure", "x_min": 62, "x_max": 82, "y_min": 33, "y_max": 35, "perte": 0.5},
]

generateur = np.random.default_rng(seed=0)


def perte_du_signal(x, y):
    """Renvoie la part du signal perdue au point (x, y), entre 0 et 1."""
    perte = 0.0
    for defaut in DEFAUTS:
        if defaut["type"] == "trou":
            distance = np.hypot(x - defaut["x"], y - defaut["y"])
            if distance <= defaut["rayon"]:
                perte = max(perte, defaut["perte"])
        elif defaut["type"] == "fissure":
            if defaut["x_min"] <= x <= defaut["x_max"] and defaut["y_min"] <= y <= defaut["y_max"]:
                perte = max(perte, defaut["perte"])
    return perte


def mesurer(x, y, bruit=0.03):
    """Mesure du capteur au point (x, y)."""
    return 1.0 - perte_du_signal(x, y) + generateur.normal(0, bruit)
