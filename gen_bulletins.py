import sys
import os
import datetime
from openpyxl import load_workbook
import database # Importer le module de base de données
from openpyxl.utils.cell import column_index_from_string

def get_bulletins_output_dir():
    """Obtient le répertoire de sortie pour les bulletins dans les Documents de l'utilisateur."""
    # Utilisation du dossier "Documents" pour une meilleure visibilité par l'utilisateur
    # et pour éviter les problèmes de permission dans Program Files.
    path = os.path.join(os.path.expanduser("~"), "Documents", "NoteFlow", "Bulletins")
    os.makedirs(path, exist_ok=True) # Crée le dossier NoteFlow/Bulletins s'il n'existe pas
    return path

# La fonction resource_path est généralement pour les fichiers inclus avec l'application (comme les images),
# pas pour les fichiers de sortie utilisateur. Si vous en avez besoin pour autre chose, gardez-la.
# Sinon, pour les chemins de sortie, utilisez des fonctions comme get_bulletins_output_dir.

# S'assurer que le dossier Resource/exemple existe et contient bulletin.xlsx
chemin_bulletin_modele = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exemplaire", "bulletin.xlsx")
# S'assurer que le dossier bulletins existe pour sauvegarder les résultats
chemin_dossier_bulletins = os.path.join(os.path.expanduser("~"), "Documents", "NoteFlow", "Bulletins") # Ce dossier sera créé s'il n'existe pas

# Chemin de sauvegarde des bulletins -> Utilisateur/Documents/NoteFlow/Bulletins
# Pour le modèle, on le cherche dans le même répertoire que gen_bulletins.py, dans un dossier "exemplaire"
if not os.path.exists(chemin_dossier_bulletins):
    os.makedirs(chemin_dossier_bulletins)

def write_value_to_sheet(sheet, row, col_identifier, value):
    """
    Écrit une valeur dans une cellule de la feuille, en gérant correctement les cellules fusionnées.
    La valeur est toujours écrite dans la cellule en haut à gauche de la plage fusionnée
    si la cellule cible (row, col_identifier) fait partie d'une fusion.

    :param sheet: L'objet feuille de calcul openpyxl.
    :param row: Le numéro de ligne (base 1).
    :param col_identifier: L'identifiant de colonne (lettre, ex: "C", ou index base 1, ex: 3).
    :param value: La valeur à écrire.
    """
    if isinstance(col_identifier, str):
        col_idx = column_index_from_string(col_identifier)
    else:
        col_idx = col_identifier

    for merged_cell_range in sheet.merged_cells.ranges:
        if merged_cell_range.min_row <= row <= merged_cell_range.max_row and \
           merged_cell_range.min_col <= col_idx <= merged_cell_range.max_col:
            # La cellule cible est dans cette plage fusionnée. Écrire dans la cellule maîtresse (en haut à gauche).
            sheet.cell(row=merged_cell_range.min_row, column=merged_cell_range.min_col).value = value
            return
    # Si la cellule n'est pas dans une plage fusionnée, écrire directement.
    sheet.cell(row=row, column=col_idx).value = value

def generate_bulletin_for_class(classe_id, semestre, annee_scolaire_saisie):
    
    print(f"Début de la génération des bulletins pour la classe ID {classe_id}, Semestre {semestre}, Année Scolaire (saisie): {annee_scolaire_saisie or 'Non spécifiée'}")

    # 1. Récupérer les informations de la classe
    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT nom_classe FROM classes WHERE id = ?", (classe_id,))
    classe_info = cursor.fetchone()
    conn.close()
    if not classe_info:
        print(f"Erreur: Classe ID {classe_id} non trouvée.")
        return False, f"Classe ID {classe_id} non trouvée."
    nom_classe = classe_info['nom_classe']

    # 2. Récupérer tous les élèves de la classe
    eleves_in_classe = database.get_eleves_by_classe_id(classe_id)
    if not eleves_in_classe:
        print(f"Aucun élève trouvé dans la classe '{nom_classe}'.")
        return False, f"Aucun élève trouvé dans la classe '{nom_classe}'."

    # 3. Récupérer tous les enseignements pour cette classe pour obtenir les coefficients de matière
    enseignements_in_classe = database.get_enseignements_for_classe(classe_id)
    enseignements_map = {ens['enseignement_id']: ens for ens in enseignements_in_classe}
    
    # 4. Utiliser l'année scolaire saisie par l'utilisateur ou calculer automatiquement
    if annee_scolaire_saisie:
        annee_scolaire = annee_scolaire_saisie
    else:
        current_year = datetime.datetime.now().year
        next_year = current_year + 1
        annee_scolaire = f"{current_year}-{next_year}" # Format standard avec tiret
    
    # 5. Préparer les données pour le calcul des moyennes et des rangs
    eleves_data_for_bulletin = [] # Stocke les données complètes pour chaque élève
    all_eleves_overall_moyennes = [] # Pour le calcul du rang global
    valid_class_overall_moyennes = [] # Pour calculer min/max moyenne de la classe

    # 6. Traiter chaque élève
    for eleve in eleves_in_classe:
        eleve_id = eleve['id']
        nom_complet = eleve['nom_complet'] # Utiliser nom_complet
        # Récupérer l'année d'étude de l'élève depuis la DB (colonne annee_etude)
        annee_etude = eleve['annee_etude'] if eleve['annee_etude'] is not None else 'N/A'

        # Récupérer toutes les notes de cet élève pour cette classe et ce semestre
        notes_eleve = database.get_all_notes_for_eleve_in_classe_semestre(eleve_id, classe_id, semestre)

        # Organiser les notes par enseignement pour faciliter les calculs par matière
        notes_by_enseignement = {}
        for note_row in notes_eleve:
            ens_id = note_row['enseignement_id']
            if ens_id not in notes_by_enseignement:
                notes_by_enseignement[ens_id] = {
                    'nom_matiere': note_row['nom_matiere'], # Nom de la matière
                    # 'matiere_coefficient' n'est plus utilisé pour le calcul de la moyenne générale
                    'notes': {} # {type_evaluation: {'note': N, 'coeff': C}}
                }
            notes_by_enseignement[ens_id]['notes'][note_row['type_evaluation']] = {
                'note': note_row['note'],
                # 'coeff' (note_coefficient) n'est plus utilisé
            }

        # Calculer les moyennes par matière et la moyenne générale pondérée de l'élève
        total_points_ponderees_global = 0
        total_coefficients_global = 0
        # Initialiser les accumulateurs pour la moyenne générale de CET élève
        sum_moyennes_semestrielles_pour_generale = 0
        count_matieres_avec_moyenne_semestrielle = 0

        subject_results = [] # Liste pour stocker les résultats par matière pour cet élève

        for ens_id, ens_data in notes_by_enseignement.items():
            nom_matiere = ens_data['nom_matiere']
            # matiere_coeff = ens_data['matiere_coefficient'] # N'est plus utilisé pour la moyenne générale
            notes = ens_data['notes']

            # Récupérer le professeur pour cette matière/classe
            prof_info = enseignements_map.get(ens_id)
            prof_nom_complet_enseignant = prof_info['prof_nom_complet'] if prof_info and prof_info['prof_nom_complet'] else "Non assigné"

            # Calculer les moyennes partielles (Interro, Devoir) et semestrielle pour cette matière
            interro_notes_valides = []
            for i_type in ["Interro 1", "Interro 2", "Interro 3"]:
                if i_type in notes and notes[i_type]['note'] is not None:
                    interro_notes_valides.append(notes[i_type]['note'])
            moyenne_interro = sum(interro_notes_valides) / len(interro_notes_valides) if interro_notes_valides else None

            devoir_notes_valides = []
            devoir1_note_val = notes.get("Devoir 1", {}).get('note') # Récupère la note directement
            devoir2_note_val = notes.get("Devoir 2", {}).get('note') # Récupère la note directement
            if devoir1_note_val is not None: devoir_notes_valides.append(devoir1_note_val)
            if devoir2_note_val is not None: devoir_notes_valides.append(devoir2_note_val)
            moyenne_devoir = sum(devoir_notes_valides) / len(devoir_notes_valides) if devoir_notes_valides else None

            # Calcul Moyenne Semestrielle pour la matière (peut être ajusté selon la règle de calcul)
            moyenne_semestrielle_matiere = None
            notes_pour_moyenne_semestrielle = []
            if moyenne_interro is not None:
                notes_pour_moyenne_semestrielle.append(moyenne_interro)
            # On utilise les notes individuelles des devoirs ici, pas la moyenne_devoir
            if devoir1_note_val is not None:
                notes_pour_moyenne_semestrielle.append(devoir1_note_val)
            if devoir2_note_val is not None:
                notes_pour_moyenne_semestrielle.append(devoir2_note_val)

            if notes_pour_moyenne_semestrielle: # S'il y a au moins une note
                moyenne_semestrielle_matiere = sum(notes_pour_moyenne_semestrielle) / len(notes_pour_moyenne_semestrielle)
                # Si tu veux strictement diviser par 3 même si une note manque (et la considérer comme 0),
                # la logique serait différente. Actuellement, on divise par le nombre de notes présentes.
                # Pour forcer la division par 3, il faudrait s'assurer que les notes manquantes sont comptées (ex: comme 0).

            # Pour la moyenne générale (non pondérée par coeff matière)
            if moyenne_semestrielle_matiere is not None:
                sum_moyennes_semestrielles_pour_generale += moyenne_semestrielle_matiere # Ajouté pour la nouvelle moyenne générale
                count_matieres_avec_moyenne_semestrielle += 1 # Ajouté pour la nouvelle moyenne générale

            # Les variables total_points_ponderees_global et total_coefficients_global ne sont plus utilisées
            # pour la moyenne générale, car nous utilisons une moyenne arithmétique simple des moyennes semestrielles.

            # Stocker les résultats pour cette matière
            subject_results.append({
                'nom_matiere': nom_matiere,
                'professeur': prof_nom_complet_enseignant,
                'moyenne_semestrielle_matiere': moyenne_semestrielle_matiere,
                'coefficient': None, # ens_data['matiere_coefficient'] n'est plus utilisé pour le calcul principal
                'moyenne_coeff_matiere': None, # N'est plus utilisé
                'moyenne_interro': moyenne_interro, # Utiliser la moyenne des interros calculée
                'devoir1': devoir1_note_val, # Note individuelle
                'devoir2': devoir2_note_val, # Note individuelle
            })

        # Calculer la Moyenne Générale de l'élève = Somme des moyennes semestrielles / Nombre de matières avec moyenne
        moyenne_generale_eleve = (sum_moyennes_semestrielles_pour_generale / count_matieres_avec_moyenne_semestrielle) \
                                 if count_matieres_avec_moyenne_semestrielle > 0 else None

        # Stocker les données complètes de l'élève pour le bulletin et le calcul du rang
        eleves_data_for_bulletin.append({
            'eleve_id': eleve_id,
            'nom_prenom': nom_complet, # Utiliser nom_complet ici aussi pour la clé
            'annee_etude': annee_etude,
            'moyenne_generale': moyenne_generale_eleve,
            'subject_results': subject_results
        })
        all_eleves_overall_moyennes.append({'eleve_id': eleve_id, 'moyenne': moyenne_generale_eleve if moyenne_generale_eleve is not None else -1.0})
        if moyenne_generale_eleve is not None and moyenne_generale_eleve >= 0:
            valid_class_overall_moyennes.append(moyenne_generale_eleve)

    # 7. Calculer les rangs globaux basés sur la moyenne générale pondérée
    # Utilisation du "Dense Ranking" standard: meilleure moyenne = 1er.
    eleve_rang_map = {} # Map eleve_id to rank (ex: {101: "1", 102: "2", ...})

    # Filtrer les élèves qui ont une moyenne calculable pour le classement
    # On considère une moyenne calculable si elle n'est pas None et >= 0
    eleves_a_classer = [data for data in all_eleves_overall_moyennes if data['moyenne'] is not None and data['moyenne'] >= 0]

    if eleves_a_classer:
        # Trier les élèves à classer par moyenne décroissante (meilleur en premier)
        eleves_a_classer.sort(key=lambda x: x['moyenne'], reverse=True)
        dense_rank_val = 0
        last_moyenne_for_rank = -2.0 # Valeur initiale qui ne devrait pas correspondre à une vraie moyenne

        for eleve_classe_data in eleves_a_classer:
            if eleve_classe_data['moyenne'] != last_moyenne_for_rank:
                dense_rank_val += 1 # Incrémente le rang seulement si la moyenne change
                last_moyenne_for_rank = eleve_classe_data['moyenne']
            eleve_rang_map[eleve_classe_data['eleve_id']] = str(dense_rank_val) # Juste le numéro du rang

    # Pour les élèves qui n'ont pas été classés (moyenne < 0 ou None), assigner "N/A"
    for eleve_data_original in all_eleves_overall_moyennes:
        if eleve_data_original['eleve_id'] not in eleve_rang_map:
            eleve_rang_map[eleve_data_original['eleve_id']] = "N/A"

    # Calculer la moyenne la plus haute et la plus basse de la classe
    moyenne_max_classe = None
    moyenne_min_classe = None
    if valid_class_overall_moyennes:
        moyenne_max_classe = max(valid_class_overall_moyennes)
        moyenne_min_classe = min(valid_class_overall_moyennes)


    # 8. Remplir et sauvegarder les bulletins pour chaque élève
    num_eleves = len(eleves_data_for_bulletin)
    print(f"\nDEBUG: Données pour les bulletins (avant remplissage Excel) - {num_eleves} élèves:")
    for i, eleve_data in enumerate(eleves_data_for_bulletin):
        eleve_id = eleve_data['eleve_id']
        nom_complet_eleve = eleve_data['nom_prenom'] # Récupérer le nom complet
        annee_etude = eleve_data['annee_etude']
        moyenne_generale_pour_bulletin = eleve_data['moyenne_generale'] # Utiliser une variable claire pour CET élève
        subject_results = eleve_data['subject_results']
        rang_eleve = eleve_rang_map.get(eleve_id, "N/A")
        print(f"  DEBUG Bulletin pour: {nom_complet_eleve}, Moyenne Générale à écrire: {moyenne_generale_pour_bulletin}, Rang à écrire: {rang_eleve}")


        # Charger le modèle de bulletin pour l'élève
        try:
            bulletin = load_workbook(chemin_bulletin_modele)
        except FileNotFoundError:
            print(f"Erreur: Modèle de bulletin non trouvé à {chemin_bulletin_modele}")
            return False, f"Modèle de bulletin non trouvé à {chemin_bulletin_modele}"
        
        feuille = bulletin.active

        # Remplir les données fixes du bulletin
        write_value_to_sheet(feuille, 8, "J", nom_complet_eleve)
        write_value_to_sheet(feuille, 10, "J", nom_classe)
        write_value_to_sheet(feuille, 15, "D", annee_scolaire)
        write_value_to_sheet(feuille, 9, "J", str(annee_etude))
        write_value_to_sheet(feuille, 11, "J", num_eleves)
        write_value_to_sheet(feuille, 33, "D", str(rang_eleve))

         # Texte du semestre dynamique
        texte_semestre_bulletin = semestre # Fallback
        if semestre == "S1":
            texte_semestre_bulletin = "1er Semestre"
        elif semestre == "S2":
            texte_semestre_bulletin = "2nd Semestre"
        elif semestre == "S3":
            texte_semestre_bulletin = "3ème Semestre"
        # La cellule pour le semestre est (3, "I") dans votre modèle actuel
        write_value_to_sheet(feuille, 3, "G", texte_semestre_bulletin)

        # Écrire les moyennes min/max de la classe
        write_value_to_sheet(feuille, 32, "H", f"{moyenne_max_classe:.2f}" if moyenne_max_classe is not None else "N/A") # Moyenne Max Classe
        write_value_to_sheet(feuille, 32, "K", f"{moyenne_min_classe:.2f}" if moyenne_min_classe is not None else "N/A") # Moyenne Min Classe
        # Vous pouvez ajouter des libellés pour ces valeurs dans votre modèle Excel, par exemple en J10 et J11

        ligne_depart = 20  # Commence à la ligne 20

        # Remplir les résultats par matière
        for j, subject_data in enumerate(subject_results):
            ligne_cible = ligne_depart + j # Chaque matière sur une nouvelle ligne

            nom_cours = subject_data['nom_matiere']
            moyenne_sem_matiere = subject_data['moyenne_semestrielle_matiere']
            professeur = subject_data['professeur']
            coefficient = subject_data['coefficient']
            
            # Notes individuelles
            moyenne_interro_matiere = subject_data['moyenne_interro'] # Moyenne des interros pour cette matière
            devoir1 = subject_data['devoir1']
            devoir2 = subject_data['devoir2']

            if moyenne_sem_matiere is not None:
                if moyenne_sem_matiere >= 16:
                    appreciation = "Très bien"
                elif moyenne_sem_matiere >= 14:
                    appreciation = "Bien"
                elif moyenne_sem_matiere >= 12:
                    appreciation = "Assez bien"
                elif moyenne_sem_matiere >= 10:
                    appreciation = "Passable"
                else:
                    appreciation = "Insuffisant"
            else:
                appreciation = "" # Laisser vide si pas de note

            # Nouvelle structure des colonnes pour les détails des matières
            # C: Nom Cours, D: Coeff. Matière, E: Moy. Interro, F: Devoir 1, G: Devoir 2, H: Moy. Sem. Matière, I: Appréciation, J: Professeur
            # Le coefficient de matière (colonne G dans ton modèle) n'est plus pertinent pour le calcul, mais on peut le laisser pour info ou le retirer du bulletin.
            write_value_to_sheet(feuille, ligne_cible, "C", nom_cours)
            write_value_to_sheet(feuille, ligne_cible, "H", f"{moyenne_sem_matiere:.2f}" if moyenne_sem_matiere is not None else "")
            write_value_to_sheet(feuille, ligne_cible, "G", subject_data['coefficient'] if subject_data['coefficient'] is not None else "1.0") # Affichage du coeff matière (non utilisé dans calculs)
            
            write_value_to_sheet(feuille, ligne_cible, "D", f"{moyenne_interro_matiere:.2f}" if moyenne_interro_matiere is not None else "")
            write_value_to_sheet(feuille, ligne_cible, "E", f"{devoir1:.2f}" if devoir1 is not None else "")
            write_value_to_sheet(feuille, ligne_cible, "F", f"{devoir2:.2f}" if devoir2 is not None else "")
            write_value_to_sheet(feuille, ligne_cible, "I", appreciation)
            write_value_to_sheet(feuille, ligne_cible, "K", professeur) # Assure-toi que c'est la bonne colonne pour le prof
             
        # Placer la moyenne générale pondérée de l'élève UNE SEULE FOIS par bulletin, après la boucle des matières
        print(f"    DEBUG ÉCRITURE EXCEL pour {nom_complet_eleve}: Moyenne Générale = {moyenne_generale_pour_bulletin}, Rang = {rang_eleve}")
        write_value_to_sheet(feuille, 32, "D", f"{moyenne_generale_pour_bulletin:.2f}" if moyenne_generale_pour_bulletin is not None else "")

        # Sauvegarder le bulletin sous un nom spécifique (Nom de l'élève)
        nom_fichier_bulletin = f"{nom_complet_eleve.replace(' ', '_')}_{nom_classe.replace(' ', '_')}_{semestre}_bulletin.xlsx"
        chemin_sauvegarde = os.path.join(chemin_dossier_bulletins, nom_fichier_bulletin)
        bulletin.save(chemin_sauvegarde)
        print(f"Bulletin généré pour {nom_complet_eleve} : {chemin_sauvegarde}")

    print(f"Génération des bulletins pour la classe '{nom_classe}' terminée.")
    return True, f"Bulletins générés pour la classe '{nom_classe}'."
