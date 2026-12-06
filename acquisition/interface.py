"""Interface simple pour un utilisateur non expert : 1. Vérifier  2. Lancer.

Utilisation :
    uv run python -m acquisition.interface
"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from acquisition.campagne import lancer_campagne, verifier_avant_campagne
from acquisition.config import charger_config


class Fenetre:
    def __init__(self, racine):
        self.racine = racine
        racine.title("Banc d'acquisition")
        self.messages = queue.Queue()  # la campagne tourne dans un autre fil : on passe par une file
        self.chemin_config = tk.StringVar(value="config/campagne_exemple.json")

        ligne = ttk.Frame(racine, padding=10)
        ligne.pack(fill="x")
        ttk.Label(ligne, text="Campagne :").pack(side="left")
        ttk.Entry(ligne, textvariable=self.chemin_config, width=40).pack(side="left", padx=5)
        ttk.Button(ligne, text="Choisir…", command=self.choisir_config).pack(side="left")

        boutons = ttk.Frame(racine, padding=(10, 0))
        boutons.pack(fill="x")
        ttk.Button(boutons, text="1. Vérifier", command=self.verifier).pack(side="left")
        self.bouton_lancer = ttk.Button(boutons, text="2. Lancer la campagne", command=self.lancer, state="disabled")
        self.bouton_lancer.pack(side="left", padx=5)

        self.barre = ttk.Progressbar(racine, length=500)
        self.barre.pack(padx=10, pady=10, fill="x")

        self.journal_texte = tk.Text(racine, height=8, width=70)
        self.journal_texte.pack(padx=10)

        self.image = tk.Label(racine)
        self.image.pack(padx=10, pady=10)

        self.lire_messages()

    def journal(self, texte):
        self.messages.put(("journal", texte))

    def choisir_config(self):
        chemin = filedialog.askopenfilename(filetypes=[("Campagne", "*.json")])
        if chemin:
            self.chemin_config.set(chemin)
            self.bouton_lancer.config(state="disabled")

    def verifier(self):
        try:
            self.config = charger_config(self.chemin_config.get())
        except (OSError, ValueError) as erreur:
            self.journal(f"Fichier de campagne illisible : {erreur}")
            return

        problemes = verifier_avant_campagne(self.config)
        if problemes:
            self.journal("À corriger avant de lancer :")
            for probleme in problemes:
                self.journal(f"  ✗ {probleme}")
            self.bouton_lancer.config(state="disabled")
        else:
            self.journal("✓ Tout est prêt : vous pouvez lancer la campagne.")
            self.bouton_lancer.config(state="normal")

    def lancer(self):
        self.bouton_lancer.config(state="disabled")
        threading.Thread(target=self.campagne_en_fond, daemon=True).start()

    def campagne_en_fond(self):
        try:
            dossier = lancer_campagne(
                self.config,
                journal=self.journal,
                progression=lambda fait, total: self.messages.put(("progression", fait / total * 100)),
            )
            self.messages.put(("image", os.path.join(dossier, "cscan.png")))
        except Exception as erreur:
            self.journal(f"✗ Campagne interrompue : {erreur}")

    def lire_messages(self):
        """Met à jour l'affichage avec les messages envoyés par la campagne."""
        while not self.messages.empty():
            sorte, contenu = self.messages.get()
            if sorte == "journal":
                self.journal_texte.insert("end", contenu + "\n")
                self.journal_texte.see("end")
            elif sorte == "progression":
                self.barre["value"] = contenu
            elif sorte == "image":
                self.photo = tk.PhotoImage(file=contenu)
                self.image.config(image=self.photo)
        self.racine.after(100, self.lire_messages)


if __name__ == "__main__":
    racine = tk.Tk()
    Fenetre(racine)
    racine.mainloop()
