"""import os
import datetime
import pandas as pd
from openpyxl import load_workbook

chemin_bulletin_modele = "Resource/exemple/bulletin.xlsx"

def globale_fonction(path):

    # Récupérer tous les fichiers dans le dossier contenant les notes

    chemin_dossier_notes =path 
    fichiers_notes = [f for f in os.listdir(chemin_dossier_notes) if f.endswith(".xlsx")]

    # Récupérer le nom du dossier contenant le fichier de notes
    nom_dossier = os.path.basename(chemin_dossier_notes)

    # Récupérer l'année scolaire
    current_year = datetime.datetime.now().year
    next_year = current_year + 1
    annee_scolaire = f"{current_year}/{next_year}"

    # Parcourir toutes les lignes dans le fichier de notes (chaque ligne correspond à un élève)

    # Générer la liste unique de tous les élèves à partir de tous les fichiers de notes
    liste_eleves = []
    for fichier in fichiers_notes:
        chemin_fichier_note = os.path.join(chemin_dossier_notes, fichier)
        feuille_notes = pd.read_excel(chemin_fichier_note)
        nom_eleve = feuille_notes.iloc[:,0].tolist() # Colonne des noms des élèves
        # Récupérer l'année effectuer
        annee_eff = feuille_notes.iloc[1,1] # Colonne du nombre d'année effectuer
        liste_eleves.extend(nom_eleve)

    # Supprimer les doublons dans la liste des élèves
    liste_eleves = list(set(liste_eleves))

    # Boucle principale : Parcourir chaque élève 
    for nom_eleve in liste_eleves:
        # Charger le modèle de bulletin pour l'élève
        bulletin = load_workbook(chemin_bulletin_modele)
        feuille = bulletin.active

        # Remplir les données fixe du bulletin
        feuille["J8"] = nom_eleve  # Nom de l'élève (Nom dans la première colonne) 
        feuille["H13"] = nom_dossier  # Nom du dossier (Section) dans la cellule J4 
        feuille["H12"] = annee_scolaire  # Année scolaire dans la cellule K4 
        feuille["J9"] = str(annee_eff) # annee effectuer dans la cellule B2

        # Ligne de départ pour les données dynamique
        ligne_depart = 20 # Commence à la ligne 20

        # Boucle 2 : Parcourir chaque fichier de notes
        for i, fichier in enumerate(fichiers_notes):
            # Charger les fichiers de notes
            chemin_fichier_note = os.path.join(chemin_dossier_notes, fichier)
            feuille_notes = pd.read_excel(chemin_fichier_note)

            if nom_eleve in feuille_notes.iloc[:,0].values:
                # Trouver l'indexe de l'apprennent
                indexe_eleve = feuille_notes[feuille_notes.iloc[:,0] == nom_eleve].index[0]


                # Récupérer le nom des fichiers sans les extensions
                nom_cours = os.path.basename(fichier).replace(".xlsx", "")

                # Calculer la cellule cible pour les données dynamique
                ligne_cible = ligne_depart + i

                # Récupérer la note de l'élève dans la feuille actuelle
                note = feuille_notes.iloc[indexe_eleve, 9] 

                # Calculer la note min et max pour ce fichier
                note_min = feuille_notes.iloc[:, 9].min() # Minimum dans la colonne J(colonne 9)
                note_max = feuille_notes.iloc[:, 9].max() # Maximum dans la colonne J(colonne 9)

                # Générer l'appréciation en fonction de la note
                if note >= 16:
                    appreciation = "Très bien"
                elif note >= 14:
                    appreciation = "Bien"
                elif note >= 12:
                    appreciation = "Assez bien"
                elif note >= 10:
                    appreciation = "Passable"
                else:
                    appreciation = "Insuffisant"

                # Placer les données dans les cellules spécifiées du bulletin
                feuille[f"C{ligne_cible}"] = nom_cours  # Cours (Nom du fichier) 
                feuille[f"E{ligne_cible}"] = note  # Insérer la note dans la cellule E20 du bulletin 
                feuille[f"I{ligne_cible}"] = appreciation  # Insérer l'appréciation dans la cellule I20 du bulletin 
                feuille[f"G{ligne_cible}"] = note_min # Note la plus faible 
                feuille[f"H{ligne_cible}"] = note_max # Note la plus élevée 
                feuille["J10"] = len(feuille_notes)  # Effectif (compter le nombre de lignes dans la feuille de notes)
                

        # Sauvegarder le bulletin sous un nom spécifique (Nom de l'élève)
        bulletin.save(f"bulletins/{nom_eleve}_bulletin.xlsx")
"""



import sys
import os
import datetime
import pandas as pd
from openpyxl import load_workbook

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

chemin_bulletin_modele = resource_path("Resource/exemple/bulletin.xlsx")

def globale_fonction(path, semestre):
    # Récupérer tous les fichiers dans le dossier contenant les notes
    chemin_dossier_notes = path
    fichiers_notes = [f for f in os.listdir(chemin_dossier_notes) if f.endswith(".xlsx")]

    # Récupérer le nom du dossier contenant le fichier de notes
    nom_dossier = os.path.basename(chemin_dossier_notes)

    # Récupérer l'année scolaire
    current_year = datetime.datetime.now().year
    next_year = current_year + 1
    annee_scolaire = f"{current_year}/{next_year}"

    # Générer la liste unique de tous les élèves à partir de tous les fichiers de notes
    liste_eleves = []
    eleve_niveau_dict = {} # Dictionnaire pour stocker l'année de chaque élève
    for fichier in fichiers_notes:
        chemin_fichier_note = os.path.join(chemin_dossier_notes, fichier)
        feuille_notes = pd.read_excel(chemin_fichier_note)
        if 'Niveau' not in feuille_notes.columns:
            print(f"Erreur le colonne 'Niveau' est absente dans {fichier}.")
            continue
        for index, row in feuille_notes.iterrows():
            nom_eleve = row.iloc[0]  # Colonne des noms des élèves
            annee_eff = row['Niveau']  # Récupérer l'années effectuée par l'élève
            
            if pd.notna(nom_eleve) and pd.notna(annee_eff): # Vérifier que ce n'est pas vide
                liste_eleves.append(nom_eleve)
                eleve_niveau_dict[nom_eleve] = annee_eff # Associer l'élève à son année

    # Supprimer les doublons dans la liste des élèves
    liste_eleves = list(set(liste_eleves))
    

    # Boucle principale : Parcourir chaque élève
    for nom_eleve in liste_eleves:
        # Charger le modèle de bulletin pour l'élève
        bulletin = load_workbook(chemin_bulletin_modele)
        feuille = bulletin.active

        # Obtenir l'année correcte pour l'élève
        annee_eff = eleve_niveau_dict.get(nom_eleve, "N/A") # Valeur par défaut si non trouvée

        # Remplir les données fixes du bulletin
        feuille["I8"] = nom_eleve  # Nom de l'élève
        feuille["G13"] = nom_dossier  # Nom du dossier
        feuille["G12"] = annee_scolaire  # Année scolaire
        feuille["I9"] = str(annee_eff)  # Année effectuée
        feuille["I4"] = str(semestre)
        feuille["I10"] = len(liste_eleves)

        # Initialiser la somme des notes et le compteur de matières
        somme_notes = 0
        compteur_matieres = 0

        # Ligne de départ pour les données dynamiques
        ligne_depart = 20  # Commence à la ligne 20

        # Boucle 2 : Parcourir chaque fichier de notes
        for i, fichier in enumerate(fichiers_notes):
            # Charger les fichiers de notes
            chemin_fichier_note = os.path.join(chemin_dossier_notes, fichier)
            feuille_notes = pd.read_excel(chemin_fichier_note)

            if nom_eleve in feuille_notes.iloc[:, 0].values:
                # Trouver l'indexe de l'élève
                indexe_eleve = feuille_notes[feuille_notes.iloc[:, 0] == nom_eleve].index[0]

                # Récupérer le nom du cours (fichier)
                nom_cours = os.path.basename(fichier).replace(".xlsx", "")

                # Calculer la cellule cible pour les données dynamiques
                ligne_cible = ligne_depart + i

                # Récupérer la note de l'élève dans la feuille actuelle
                note = feuille_notes.iloc[indexe_eleve, 9]

                # Ajouter la note à la somme et incrémenter le compteur des matières
                somme_notes += note
                compteur_matieres += 1

                # Calculer la note min et max pour ce fichier
                note_min = feuille_notes.iloc[:, 9].min()  # Minimum dans la colonne J
                note_max = feuille_notes.iloc[:, 9].max()  # Maximum dans la colonne J

                # Générer l'appréciation en fonction de la note
                if note >= 16:
                    appreciation = "Très bien"
                elif note >= 14:
                    appreciation = "Bien"
                elif note >= 12:
                    appreciation = "Assez bien"
                elif note >= 10:
                    appreciation = "Passable"
                else:
                    appreciation = "Insuffisant"

                # Placer les données dans les cellules spécifiées du bulletin
                feuille[f"C{ligne_cible}"] = nom_cours  # Cours
                feuille[f"D{ligne_cible}"] = note  # Note
                feuille[f"H{ligne_cible}"] = appreciation  # Appréciation
                feuille[f"f{ligne_cible}"] = note_min  # Note la plus faible
                feuille[f"G{ligne_cible}"] = note_max  # Note la plus élevée

        # Calculer la moyenne totale de l'élève
        moyenne_totale = somme_notes / compteur_matieres if compteur_matieres > 0 else 0

        # Placer la moyenne totale dans le bulletin
        feuille["D32"] = f"{moyenne_totale:.2f}"

        # Sauvegarder le bulletin sous un nom spécifique (Nom de l'élève)
        bulletin.save(resource_path(f"bulletins/{nom_eleve}_bulletin.xlsx"))
