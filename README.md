# Banc d'acquisition robotisé (simulé)

Un mini-banc de **contrôle non destructif** entièrement simulé : un robot déplace un capteur au-dessus d'une plaque, point par point, pour y trouver des défauts cachés (un trou, une fissure).

Le projet reproduit, en petit, le problème d'un vrai banc de mesure : **deux programmes écrits dans deux langages différents doivent communiquer de façon fiable**, et la campagne de mesure doit rester **simple à lancer pour un utilisateur non expert**.

| Programme | Langage | Rôle |
|---|---|---|
| `robot/robot_sim` | C++ | pilote les déplacements, comme un vrai contrôleur de robot |
| `acquisition/` | Python | pilote la campagne : trajectoire, mesures, fichiers, interface |

![C-scan obtenu](docs/cscan_exemple.png)

*Image C-scan obtenue : 1 326 points mesurés en 9 s. Le trou (à gauche) et la fissure (à droite) apparaissent en sombre.*

## Comment ça marche

![Schéma détaillé du projet](docs/schema-projet.png)

*Le schéma détaillé (architecture, échanges message par message, trajectoire, gestion des erreurs, résultats) existe aussi en [PDF](docs/schema-projet.pdf).*

Vue d'ensemble simplifiée :

```mermaid
flowchart LR
    U[Utilisateur] -->|1. Vérifier<br>2. Lancer| I[Interface Tkinter<br>acquisition/interface.py]
    I --> C[Campagne<br>acquisition/campagne.py]
    C -->|ordres TCP<br>MOVE x y, HOME, STATUS| R[Robot simulé C++<br>robot/robot_sim.cpp]
    R -->|réponse TCP<br>OK x y / ERR moteur| C
    R -.->|état UDP toutes les 200 ms<br>ETAT PRET x y| S[Suivi UDP<br>acquisition/suivi_udp.py]
    S -.->|robot vivant ?| C
    C -->|mesure au point x y| K[Capteur simulé<br>acquisition/capteur.py]
    C --> F[(resultats/<br>mesures.csv<br>metadonnees.json<br>cscan.png)]
```

**Deux canaux de communication, chacun pour son usage :**

- **TCP (port 5050) pour les ordres.** On a besoin d'être sûr qu'un ordre arrive et d'avoir une réponse : `MOVE 30 20` → `OK 30.0 20.0`, ou `ERR moteur`.
- **UDP (port 5051) pour l'état du robot.** Le robot envoie « je suis vivant, voici où je suis » toutes les 200 ms. Si un message se perd, ce n'est pas grave, le suivant arrive. Si plus rien n'arrive pendant 1 s, la campagne s'arrête proprement au lieu de rester bloquée.

## Ce qui rend la campagne fiable

- **Vérifications avant de lancer.** Le fichier de campagne est-il correct ? La zone est-elle dans la portée du robot ? Le robot répond-il ? Le dossier de résultats est-il accessible ? Chaque problème est expliqué en français clair.
- **Pannes récupérées.** Avec `--panne 0.05`, le robot refuse 5 % des déplacements (`ERR moteur`). L'application réessaie jusqu'à 5 fois et se reconnecte si la connexion est coupée. Une position impossible (`ERR hors_limites`) n'est pas réessayée.
- **Trajectoire en aller-retour.** Le robot ne revient pas au début de chaque ligne : on gagne du temps.
- **Résultats traçables.** Chaque campagne crée son propre dossier daté avec les mesures (CSV), les paramètres utilisés (JSON) et l'image C-scan (PNG).

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et un compilateur C++ (clang ou g++).

```bash
uv sync      # installe numpy, matplotlib et pytest
make robot   # compile le robot simulé
```

## Utilisation

Dans un premier terminal, on démarre le robot (avec 5 % de pannes simulées) :

```bash
./robot/robot_sim --panne 0.05
```

Dans un second terminal, avec l'interface :

```bash
uv run python -m acquisition.interface
```

Ou en ligne de commande :

```bash
uv run python -m acquisition.campagne config/campagne_exemple.json
```

```
Campagne « plaque_composite_01 » : 1326 points à mesurer.
Terminé en 8.8 s (74 erreurs récupérées).
Résultats dans : resultats/plaque_composite_01_2026-12-01_11-07-42
```

Si le robot est éteint, l'utilisateur sait quoi faire :

```
La campagne ne peut pas démarrer :
 - Impossible de joindre le robot sur 127.0.0.1:5050. Vérifiez qu'il est allumé et que le programme robot_sim tourne.
```

Pour changer de plaque, de zone ou de pas, il suffit de copier et modifier `config/campagne_exemple.json`.

## Tests

```bash
make test
```

Les tests vérifient le capteur, la trajectoire et les contrôles de configuration. Ils lancent aussi **une vraie campagne contre le programme C++ avec 20 % de pannes**, pour vérifier qu'elle va jusqu'au bout.

## Structure

```
robot/robot_sim.cpp        robot simulé : serveur TCP + envoi d'état UDP
acquisition/
  config.py                lecture et contrôle du fichier de campagne
  robot_client.py          client TCP : ordres, réessais, reconnexion
  suivi_udp.py             écoute de l'état du robot en UDP
  capteur.py               capteur simulé : une plaque avec 2 défauts cachés
  campagne.py              vérifications, scan, enregistrement des résultats
  interface.py             interface Tkinter : 1. Vérifier  2. Lancer
config/campagne_exemple.json
tests/test_acquisition.py
```

## Limites

- Tout est simulé : le capteur renvoie un signal calculé, pas une vraie mesure ultrasonore ou thermique.
- Le robot simulé se déplace sur 2 axes, dans un plan. Un vrai bras robotisé demanderait de gérer l'orientation du capteur.
- Robot et acquisition tournent sur le même ordinateur (`127.0.0.1`). Sur deux machines, il suffit de changer l'adresse dans le fichier de campagne, côté Python, et l'adresse d'envoi UDP, côté C++.
