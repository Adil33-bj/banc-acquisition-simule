import os
import shutil
import subprocess
import time

import pytest

from acquisition import capteur
from acquisition.campagne import lancer_campagne, trajectoire_serpentin, verifier_avant_campagne
from acquisition.config import erreurs_config

RACINE = os.path.dirname(os.path.dirname(__file__))
ROBOT = os.path.join(RACINE, "robot", "robot_sim")


def config_test(dossier):
    return {
        "echantillon": "test",
        "zone": {"x_min": 20, "x_max": 40, "y_min": 10, "y_max": 30},
        "pas_mm": 5,
        "robot": {"hote": "127.0.0.1", "port_tcp": 5050, "port_udp": 5051},
        "dossier_resultats": str(dossier),
    }


# --- Tests sans robot ---

def test_le_defaut_donne_un_signal_plus_faible():
    assert capteur.mesurer(30, 20, bruit=0) < capteur.mesurer(90, 45, bruit=0)


def test_trajectoire_en_aller_retour():
    points, xs, ys = trajectoire_serpentin({"x_min": 0, "x_max": 10, "y_min": 0, "y_max": 5}, 5)
    assert len(points) == len(xs) * len(ys) == 6
    # 1re ligne de gauche à droite, 2e ligne de droite à gauche
    assert [p[2] for p in points] == [0, 5, 10, 10, 5, 0]


def test_config_invalide_detectee(tmp_path):
    config = config_test(tmp_path)
    config["zone"]["x_max"] = 500  # hors de portée du robot
    assert erreurs_config(config)


def test_verification_signale_un_robot_eteint(tmp_path):
    config = config_test(tmp_path)
    config["robot"]["port_tcp"] = 5999  # aucun robot sur ce port
    problemes = verifier_avant_campagne(config)
    assert any("Impossible de joindre le robot" in p for p in problemes)


# --- Test complet avec le vrai programme C++ ---

@pytest.fixture
def robot():
    if not os.path.exists(ROBOT):
        if shutil.which("c++") is None:
            pytest.skip("pas de compilateur C++")
        subprocess.run(["make", "robot"], cwd=RACINE, check=True)
    processus = subprocess.Popen([ROBOT, "--panne", "0.2"], stdout=subprocess.DEVNULL)
    time.sleep(0.3)
    yield
    processus.terminate()
    processus.wait()


def test_campagne_complete_malgre_les_pannes(robot, tmp_path):
    config = config_test(tmp_path)
    assert verifier_avant_campagne(config) == []

    dossier = lancer_campagne(config, journal=lambda texte: None)

    for fichier in ["mesures.csv", "metadonnees.json", "cscan.png"]:
        assert os.path.exists(os.path.join(dossier, fichier))
    with open(os.path.join(dossier, "mesures.csv")) as f:
        assert len(f.readlines()) == 1 + 5 * 5  # en-tête + 25 points
