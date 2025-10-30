import sqlite3
import pandas as pd
import hashlib # Pour le hachage des mots de passe
import os
import random
import string
import datetime

def get_user_data_dir():
    """Obtient le répertoire de données d'application spécifique à l'utilisateur."""
    path = os.getenv('LOCALAPPDATA')
    if path is None: # Fallback pour d'autres OS ou si LOCALAPPDATA n'est pas défini
        path = os.path.join(os.path.expanduser("~"), ".NoteFlowData") # Moins standard sous Windows
    
    app_data_dir = os.path.join(path, "NoteFlow")
    os.makedirs(app_data_dir, exist_ok=True) # Crée le dossier s'il n'existe pas
    return app_data_dir


DATABASE_URL = os.path.join(get_user_data_dir(), "noteflow.db")

def get_db_connection():
    """Crée et retourne une connexion à la base de données."""
    conn = sqlite3.connect(DATABASE_URL)
    conn.row_factory = sqlite3.Row # Permet d'accéder aux colonnes par leur nom
    return conn

def create_tables():
    """Crée les tables dans la base de données si elles n'existent pas."""
    conn = get_db_connection()
    cursor = conn.cursor()


    # Table des utilisateurs pour l'authentification
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS utilisateurs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        mot_de_passe_hash TEXT NOT NULL,
        role TEXT DEFAULT 'utilisateur', -- ex: 'admin', 'professeur', 'utilisateur'
        UNIQUE (nom, prenom) -- Chaque combinaison nom/prénom doit être unique
    )
    """)

    # Table des classes (ex: 6ème A, Terminale S)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom_classe TEXT NOT NULL UNIQUE
    )
    """)


    # Table des matières
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS matieres (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom_matiere TEXT NOT NULL UNIQUE
    )
    """)

    # Table des élèves
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS eleves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,        
        nom_complet TEXT NOT NULL,
        date_naissance TEXT, -- Format YYYY-MM-DD
        sexe TEXT, -- M, F, Autre
        classe_id INTEGER,
        filiere_section TEXT,
        annee_etude TEXT, -- ex: 1ère Année, 2nde
        provenance TEXT,
        date_inscription TEXT, -- Format YYYY-MM-DD
        contact_parent TEXT
    )
    """)

    # Table des professeurs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS professeurs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom_complet TEXT NOT NULL UNIQUE,
        salt TEXT,
        mot_de_passe_hash TEXT
    )
    """)

    # Table des enseignements (lie une matière à une classe et à un professeur)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS enseignements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classe_id INTEGER NOT NULL,
        matiere_id INTEGER NOT NULL,
        professeur_id INTEGER, -- Peut être NULL si pas encore assigné ou si le prof est supprimé
        coefficient_matiere REAL DEFAULT 1.0, -- Coefficient global de la matière pour cette classe
        FOREIGN KEY (classe_id) REFERENCES classes (id) ON DELETE CASCADE,
        FOREIGN KEY (matiere_id) REFERENCES matieres (id) ON DELETE CASCADE,
        FOREIGN KEY (professeur_id) REFERENCES professeurs (id) ON DELETE SET NULL,
        UNIQUE (classe_id, matiere_id) -- Une matière ne peut être enseignée qu'une fois par classe (par un prof)
    )
    """)

    # Table des notes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        eleve_id INTEGER NOT NULL,
        enseignement_id INTEGER NOT NULL, -- Lie la note à un enseignement (matière dans une classe)
        semestre TEXT NOT NULL, -- ex: "S1", "S2", "S3"
        type_evaluation TEXT NOT NULL, -- ex: "Interro 1", "Devoir 1", "Composition"
        note REAL NOT NULL,
        coefficient REAL DEFAULT 1.0,
        date_evaluation TEXT, -- Format YYYY-MM-DD
        commentaire TEXT,
        FOREIGN KEY (eleve_id) REFERENCES eleves (id) ON DELETE CASCADE,
        FOREIGN KEY (enseignement_id) REFERENCES enseignements (id) ON DELETE CASCADE,
        UNIQUE (eleve_id, enseignement_id, semestre, type_evaluation) -- Assure une seule note par type d'éval pour un élève/ens/semestre
    )
    """)

    conn.commit()
    conn.close()
    print("Tables créées ou déjà existantes.")

# --- Fonctions pour le hachage de mot de passe ---
def hash_password(password):
    """Hache un mot de passe en utilisant SHA256 avec un sel.
    Retourne le sel et le hachage.
    Pour une meilleure sécurité, considérez passlib avec Argon2, scrypt ou PBKDF2.
    """
    salt = os.urandom(16) # Génère un sel de 16 bytes
    salted_password = salt + password.encode('utf-8')
    hashed_password = hashlib.sha256(salted_password).hexdigest()
    return salt.hex(), hashed_password # Stocker le sel (en hex) et le hachage
 

# --- Fonctions pour les CLASSES ---
def add_classe(nom_classe):
    """Ajoute une nouvelle classe à la base de données."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO classes (nom_classe) VALUES (?)", (nom_classe,))
        conn.commit()
        print(f"Classe '{nom_classe}' ajoutée avec succès. ID: {cursor.lastrowid}")
        return cursor.lastrowid
    except sqlite3.IntegrityError: # Gère le cas où nom_classe est UNIQUE et déjà existant
        print(f"Erreur: La classe '{nom_classe}' existe déjà.")
        return None
    finally:
        conn.close()

# --- Fonctions pour les UTILISATEURS ---
def add_user(nom, prenom, mot_de_passe, role='utilisateur'):
    """Ajoute un nouvel utilisateur à la base de données avec un mot de passe haché."""
    conn = get_db_connection()
    cursor = conn.cursor()
    # Pour les utilisateurs de l'app de bureau, on peut garder l'ancien système de hachage
    # ou le migrer aussi. Pour l'instant, on le laisse simple.
    simple_hashed_password = hashlib.sha256(mot_de_passe.encode('utf-8')).hexdigest()
    try:
        cursor.execute("""
            INSERT INTO utilisateurs (nom, prenom, mot_de_passe_hash, role)
            VALUES (?, ?, ?, ?)
        """, (nom, prenom, simple_hashed_password, role))
        conn.commit()
        print(f"Utilisateur '{prenom} {nom}' ajouté avec succès. Rôle: {role}")
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        print(f"Erreur: L'utilisateur '{prenom} {nom}' existe déjà.")
        return None
    except sqlite3.Error as e:
        print(f"Erreur lors de l'ajout de l'utilisateur: {e}")
        return None
    finally:
        conn.close()

def get_user_by_credentials(nom, prenom):
    """Récupère un utilisateur par son nom et prénom."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom, prenom, mot_de_passe_hash, role FROM utilisateurs WHERE nom = ? AND prenom = ?", (nom, prenom))
    user = cursor.fetchone() # Retourne un sqlite3.Row ou None
    conn.close()
    return user

def verify_user_password(nom, prenom, mot_de_passe_fourni):
    """Vérifie si le mot de passe fourni correspond à celui stocké pour l'utilisateur."""
    user = get_user_by_credentials(nom, prenom)
    if user:
        mot_de_passe_hash_stocke = user['mot_de_passe_hash']
        mot_de_passe_fourni_simple_hash = hashlib.sha256(mot_de_passe_fourni.encode('utf-8')).hexdigest()
        if mot_de_passe_fourni_simple_hash == mot_de_passe_hash_stocke:
            return True # Mot de passe correct
    return False # Utilisateur non trouvé ou mot de passe incorrect

def add_user_if_empty(nom, prenom, mot_de_passe, role='admin'):
    """Ajoute un utilisateur spécifié si la table utilisateurs est vide."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM utilisateurs")
    count = cursor.fetchone()[0]
    conn.close()
    if count == 0:
        print(f"La table utilisateurs est vide. Ajout de l'utilisateur par défaut: {prenom} {nom}")
        add_user(nom, prenom, mot_de_passe, role)
    else:
        print("La table utilisateurs n'est pas vide. Aucun utilisateur par défaut ajouté.")

def add_matiere(nom_matiere):
    """Ajoute une nouvelle matière à la base de données."""
    # Vérification pour s'assurer que la table matieres existe bien (elle est créée dans create_tables)
    # Cette fonction est correcte telle quelle.
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO matieres (nom_matiere) VALUES (?)", (nom_matiere,))
        conn.commit()
        print(f"Matière '{nom_matiere}' ajoutée avec succès. ID: {cursor.lastrowid}")
        return cursor.lastrowid
    except sqlite3.IntegrityError: # Gère le cas où nom_matiere est UNIQUE et déjà existant
        print(f"Erreur: La matière '{nom_matiere}' existe déjà.")
        return None
    finally:
        conn.close()

def get_all_classes():
    """Récupère toutes les classes de la base de données, triées par nom."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom_classe FROM classes ORDER BY nom_classe")
    classes = cursor.fetchall()
    conn.close()
    return classes


def get_all_matieres():
    """Récupère toutes les matières de la base de données, triées par nom."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom_matiere FROM matieres ORDER BY nom_matiere")
    matieres = cursor.fetchall() # Retoune une liste de sqlite3.Row
    conn.close()
    return matieres

def delete_classe_by_id(classe_id):
    """Supprime une classe par son ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # ON DELETE CASCADE sur la table 'enseignements' s'occupera des enseignements liés.
        # ON DELETE CASCADE sur la table 'notes' (via enseignements) s'occupera des notes.
        # Il faudra gérer la mise à NULL de classe_id dans la table eleves manuellement ou ajouter ON DELETE SET NULL.
        cursor.execute("UPDATE eleves SET classe_id = NULL WHERE classe_id = ?", (classe_id,))
        cursor.execute("DELETE FROM classes WHERE id = ?", (classe_id,))
        conn.commit()
        return True, "Classe supprimée avec succès (et élèves déliés)."
    finally:
        conn.close()

def delete_matiere_by_id(matiere_id):
    """Supprime une matière par son ID. Vérifie si elle est utilisée par des professeurs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    # Doit maintenant vérifier si la matière est utilisée dans la table 'enseignements'
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM enseignements WHERE matiere_id = ?", (matiere_id,))
        if cursor.fetchone()[0] > 0:
            return False, "Impossible de supprimer : matière utilisée dans un ou plusieurs enseignements (classes)."
        cursor.execute("DELETE FROM matieres WHERE id = ?", (matiere_id,))
        conn.commit()
        return True, "Matière supprimée avec succès."
    finally:
        conn.close()

def generate_password(longueur=8):
    """Génère un mot de passe aléatoire composé de lettres et chiffres"""
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(longueur))

def add_professeur(nom_complet):
    """Ajoute un nouveau professeur à la base de données."""
    password_clair = generate_password()
    salt_hex, password_hache = hash_password(password_clair) # Utilise la nouvelle fonction de hachage

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO professeurs (nom_complet, salt, mot_de_passe_hash)
            VALUES (?, ?, ?)
        """, (nom_complet, salt_hex, password_hache))
        conn.commit()
        print(f"Professeur '{nom_complet}' ajouté avec succès. ID: {cursor.lastrowid}")
        print(f"Mot de passe temporaire générer : {password_clair}")
        return cursor.lastrowid
    except sqlite3.Error as e:
        print(f"Erreur lors de l'ajout du professeur: {e}")
        return None
    finally:
        conn.close()

def add_column_password():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Vérifier si la colonne existe déjà
    cursor.execute("PRAGMA table_info(professeurs);")
    columns = [col[1] for col in cursor.fetchall()]

    if 'salt' not in columns:
        cursor.execute("ALTER TABLE professeurs ADD COLUMN salt TEXT;")
        conn.commit()
        print("Colonne 'salt' ajoutée avec succès à la table professeurs.")
    else:
        print("La colonne 'salt' existe déjà dans la table professeurs.")

    if 'mot_de_passe_hash' not in columns:
        cursor.execute("ALTER TABLE professeurs ADD COLUMN mot_de_passe_hash TEXT;")
        conn.commit()
        print("Colonne 'mot_de_passe_hash' ajoutée avec succès à la table professeurs.")
    else:
        print("La colonne 'mot_de_passe_hash' existe déjà.")
    conn.close()

def add_last_login_column_to_professors():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(professeurs);")
    columns = [col[1] for col in cursor.fetchall()]
    if 'derniere_connexion' not in columns:
        cursor.execute("ALTER TABLE professeurs ADD COLUMN derniere_connexion TEXT;")
        conn.commit()
        print("Colonne 'derniere_connexion' ajoutée avec succès à la table professeurs.")
    conn.close()

def affecter_mots_de_passe_aux_professeurs():
    "Affecter un mot de passe au professeurs qui n'en ont pas encore."
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, nom_complet FROM professeurs
        WHERE mot_de_passe_hash IS NULL OR mot_de_passe_hash = '' 
    """)

    professeurs_sans_mdp = cursor.fetchall()

    if not professeurs_sans_mdp:
        print("Tous les professeurs ont un mot de passe.")
        conn.close()
        return
    
    print("Attribution des mots de passe : ")
    for prof in professeurs_sans_mdp:
        mot_de_passe_clair = generate_password()
        salt_hex, mot_de_passe_hache = hash_password(mot_de_passe_clair)

        cursor.execute("""
            UPDATE professeurs 
            SET salt = ?, mot_de_passe_hash = ?
            WHERE id = ?
            """, (salt_hex, mot_de_passe_hache, prof["id"]))
        
        print(f"{prof['nom_complet']} --> Mot de passe temporaire = {mot_de_passe_clair}")
    
    conn.commit()
    conn.close()
    print("Mise à jour des mots de passes terminé.")

def get_professeur_by_nom_complet(nom_complet):
    """Récupère un professeur par son nom complet."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom_complet, salt, mot_de_passe_hash FROM professeurs WHERE nom_complet = ?", (nom_complet,))
    prof = cursor.fetchone()
    conn.close()
    return prof

def verify_professeur_password(nom_complet, mot_de_passe_fourni):
    """Vérifie le mot de passe d'un professeur en utilisant son sel stocké."""
    prof = get_professeur_by_nom_complet(nom_complet)
    if prof and prof['salt'] and prof['mot_de_passe_hash']:
        salt = bytes.fromhex(prof['salt'])
        mot_de_passe_hash_stocke = prof['mot_de_passe_hash']
        
        salted_password_fourni = salt + mot_de_passe_fourni.encode('utf-8')
        mot_de_passe_fourni_hash = hashlib.sha256(salted_password_fourni).hexdigest()
        
        if mot_de_passe_fourni_hash == mot_de_passe_hash_stocke:
            # Mettre à jour la date de dernière connexion
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn_update = get_db_connection()
            cursor_update = conn_update.cursor()
            cursor_update.execute("UPDATE professeurs SET derniere_connexion = ? WHERE id = ?", (now, prof['id']))
            conn_update.commit()
            conn_update.close()
            return prof['id'] # Retourne l'ID du professeur pour la session
    return None # Non trouvé, pas de sel/hash, ou mot de passe incorrect

def get_all_professeurs():
    """
    Récupère tous les professeurs avec le nom de leur matière principale.
    Retourne une liste de dictionnaires.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    # Utilisation de LEFT JOIN au cas où un professeur n'aurait pas de matière principale assignée (matiere_principale_id est NULL)
    # On ne sélectionne plus le contact
    cursor.execute("""
        SELECT p.id, p.nom_complet, p.derniere_connexion
        FROM professeurs p
        ORDER BY p.nom_complet
    """)
    professeurs = cursor.fetchall() # Retourne une liste de sqlite3.Row
    conn.close()
    return professeurs

def delete_professeur_by_id(prof_id):
    """Supprime un professeur par son ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM professeurs WHERE id = ?", (prof_id,))
        conn.commit()
        if cursor.rowcount > 0:
            return True, "Professeur supprimé avec succès."
        else:
            return False, "Aucun professeur trouvé avec cet ID."
    except sqlite3.Error as e:
        print(f"Erreur lors de la suppression du professeur: {e}")
        return False, f"Erreur lors de la suppression: {e}"
    finally:
        conn.close()

# --- Fonctions pour les ENSEIGNEMENTS ---
def add_enseignement(classe_id, matiere_id, professeur_id=None, coefficient_matiere=1.0):
    """Ajoute un enseignement (une matière à une classe, potentiellement avec un professeur)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO enseignements (classe_id, matiere_id, professeur_id, coefficient_matiere)
            VALUES (?, ?, ?, ?)
        """, (classe_id, matiere_id, professeur_id, coefficient_matiere))
        conn.commit()
        print(f"Enseignement ajouté pour classe_id {classe_id}, matiere_id {matiere_id}. ID: {cursor.lastrowid}")
        return cursor.lastrowid
    except sqlite3.IntegrityError: # Gère le cas UNIQUE (classe_id, matiere_id)
        print(f"Erreur: La matière ID {matiere_id} est déjà enseignée dans la classe ID {classe_id}.")
        return None
    except sqlite3.Error as e:
        print(f"Erreur lors de l'ajout de l'enseignement: {e}")
        return None
    finally:
        conn.close()

def get_enseignements_for_classe(classe_id):
    """
    Récupère tous les enseignements pour une classe donnée,
    avec le nom de la matière et le nom/prénom du professeur.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            e.id AS enseignement_id,
            m.nom_matiere,            
            p.nom_complet AS prof_nom_complet,
            e.coefficient_matiere,
            e.classe_id -- Ajout de classe_id ici
        FROM enseignements e
        JOIN matieres m ON e.matiere_id = m.id 
        LEFT JOIN professeurs p ON e.professeur_id = p.id
        WHERE e.classe_id = ?
        ORDER BY m.nom_matiere
    """, (classe_id,))
    enseignements = cursor.fetchall()
    conn.close()
    return enseignements

def get_enseignement_details(enseignement_id):
    """
    Récupère les détails d'un enseignement spécifique,
    y compris le nom de la classe et le nom de la matière.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            e.id AS enseignement_id,
            c.id AS classe_id,
            c.nom_classe,
            m.nom_matiere
        FROM enseignements e
        JOIN classes c ON e.classe_id = c.id
        JOIN matieres m ON e.matiere_id = m.id
        WHERE e.id = ?
    """, (enseignement_id,))
    enseignement = cursor.fetchone()
    conn.close()
    return enseignement

def update_professeur_for_enseignement(enseignement_id, professeur_id):
    """Met à jour le professeur pour un enseignement spécifique."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE enseignements SET professeur_id = ? WHERE id = ?", (professeur_id, enseignement_id))
        conn.commit()
        return True, "Professeur mis à jour pour l'enseignement."
    except sqlite3.Error as e:
        print(f"Erreur lors de la mise à jour du professeur pour l'enseignement: {e}")
        return False, f"Erreur: {e}"
    finally:
        conn.close()

def delete_enseignement(enseignement_id):
    """Supprime un enseignement (une matière d'une classe)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM enseignements WHERE id = ?", (enseignement_id,))
        conn.commit()
        return True, "Enseignement supprimé avec succès."
    except sqlite3.Error as e:
        print(f"Erreur lors de la suppression de l'enseignement: {e}")
        return False, f"Erreur: {e}"
    finally:
        conn.close()

def update_enseignement_coefficient(enseignement_id, coefficient_matiere):
    """Met à jour le coefficient de matière pour un enseignement spécifique."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE enseignements SET coefficient_matiere = ? WHERE id = ?", (coefficient_matiere, enseignement_id))
        conn.commit()
        return True, "Coefficient de la matière mis à jour avec succès."
    except sqlite3.Error as e:
        print(f"Erreur lors de la mise à jour du coefficient de la matière: {e}")
        return False, f"Erreur: {e}"
    finally:
        conn.close()

def get_all_notes_for_eleve_in_classe_semestre(eleve_id, classe_id, semestre):
    """
    Récupère toutes les notes pour un élève donné, dans une classe spécifique, pour un semestre donné,
    incluant les informations sur l'enseignement et la matière.
    Retourne une liste de dictionnaires (chaque dict est une note avec ses détails).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            n.type_evaluation,
            n.note,
            n.coefficient AS note_coefficient, -- Coefficient spécifique à cette évaluation
            e.id AS enseignement_id,
            m.nom_matiere,
            e.coefficient_matiere AS matiere_coefficient -- Coefficient global de la matière
        FROM notes n
        JOIN enseignements e ON n.enseignement_id = e.id
        JOIN matieres m ON e.matiere_id = m.id
        WHERE n.eleve_id = ? AND n.semestre = ? AND e.classe_id = ?
    """, (eleve_id, semestre, classe_id))
    notes = cursor.fetchall()
    conn.close()
    return notes

def get_all_notes_for_student_subject(eleve_id, enseignement_id):
    """
    Récupère toutes les notes d'un élève pour un enseignement spécifique,
    ordonnées par semestre puis par type d'évaluation pour l'analyse de tendance.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    # L'ordre est crucial pour la régression linéaire
    cursor.execute("""
        SELECT semestre, type_evaluation, note
        FROM notes
        WHERE eleve_id = ? AND enseignement_id = ?
        ORDER BY semestre,
                 CASE type_evaluation
                     WHEN 'Interro 1' THEN 1 WHEN 'Interro 2' THEN 2
                     WHEN 'Interro 3' THEN 3 WHEN 'Devoir 1' THEN 4
                     WHEN 'Devoir 2' THEN 5 ELSE 6
                 END
    """, (eleve_id, enseignement_id))
    notes = cursor.fetchall()
    conn.close()
    return notes

# --- Fonctions pour les détails spécifiques (appelées depuis NoteFlow.py) ---
def get_eleve_details(eleve_id):
    """Récupère les détails complets d'un élève, y compris le nom de sa classe."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.*, c.nom_classe
        FROM eleves e
        LEFT JOIN classes c ON e.classe_id = c.id
        WHERE e.id = ?
    """, (eleve_id,))
    eleve = cursor.fetchone()
    conn.close()
    return eleve

def update_eleve_inscription_info(eleve_id, data):
    """Met à jour les informations d'inscription d'un élève."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE eleves SET
            filiere_section = ?, annee_etude = ?, provenance = ?,
            date_inscription = ?, contact_parent = ?
            WHERE id = ?
        """, (data.get('filiere_section'), data.get('annee_etude'), data.get('provenance'),
              data.get('date_inscription'), data.get('contact_parent'), eleve_id))
        conn.commit()
        return True, "Informations d'inscription mises à jour."
    except sqlite3.Error as e:
        return False, f"Erreur SQLite: {e}"
    finally:
        conn.close()

def update_eleve_details(eleve_id, data):
    """Met à jour les informations de base d'un élève."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE eleves SET
            nom_complet = ?, date_naissance = ?, sexe = ?, classe_id = ?
            WHERE id = ?
        """, (data.get('nom_complet'), data.get('date_naissance'), data.get('sexe'),
              data.get('classe_id'), eleve_id))
        conn.commit()
        return True, "Informations de base de l'élève mises à jour."
    except sqlite3.Error as e:
        return False, f"Erreur SQLite: {e}"
    finally:
        conn.close()
def get_professeur_details(prof_id):
    """Récupère les détails d'un professeur."""
    conn = get_db_connection()
    cursor = conn.cursor()
    # La table professeurs a 'nom_complet'. NoteFlow.py s'attend à 'nom' et 'prenom' séparés.
    # Pour simplifier, on retourne nom_complet. L'UI devra s'adapter ou on décompose ici.
    # Ici, on va juste retourner ce qu'on a.
    cursor.execute("SELECT id, nom_complet, derniere_connexion FROM professeurs WHERE id = ?", (prof_id,))
    prof = cursor.fetchone()
    conn.close()
    # NoteFlow.py s'attend à prof['prenom'] et prof['nom'].
    # On va retourner nom_complet et l'UI devra l'utiliser tel quel ou on le splitte.
    # Pour l'instant, on retourne le dict tel quel. L'UI devra être adaptée.
    return prof

def update_professeur_details(prof_id, nom_complet):
    """Met à jour le nom complet d'un professeur."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE professeurs SET nom_complet = ? WHERE id = ?
        """, (nom_complet, prof_id))
        conn.commit()
        return True, "Nom du professeur mis à jour."
    except sqlite3.Error as e:
        return False, f"Erreur SQLite: {e}"
    finally:
        conn.close()

# --- Fonctions pour les ÉLÈVES (avec classe) ---

def add_eleve_with_class(nom_complet, date_naissance, sexe, classe_id, filiere, annee, provenance, date_inscription, contact_parent):
    """Ajoute un nouvel élève avec l'ID de sa classe."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO eleves (nom_complet, date_naissance, sexe, classe_id, filiere_section, annee_etude, provenance, date_inscription, contact_parent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (nom_complet, date_naissance, sexe, classe_id, filiere, annee, provenance, date_inscription, contact_parent))
        conn.commit()
        return cursor.lastrowid  # Retourne l'ID du nouvel élève
    except sqlite3.Error as e:
        print(f"Erreur lors de l'ajout de l'élève: {e}")
        return None
    finally:
        conn.close()

def get_all_eleves_with_class():
    """Récupère tous les élèves avec le nom de leur classe."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.*, c.nom_classe
        FROM eleves e
        LEFT JOIN classes c ON e.classe_id = c.id
        ORDER BY e.nom_complet
    """)
    eleves = cursor.fetchall()
    conn.close()
    return eleves

def delete_eleve_by_id(eleve_id):
    """Supprime un élève par son ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # ON DELETE CASCADE sur la table 'notes' s'occupera des notes liées à cet élève.
        cursor.execute("DELETE FROM eleves WHERE id = ?", (eleve_id,))
        conn.commit()
        if cursor.rowcount > 0:
            return True, "Élève supprimé avec succès."
        else:
            return False, "Aucun élève trouvé avec cet ID."
    except sqlite3.Error as e:
        return False, f"Erreur SQLite lors de la suppression de l'élève: {e}"
    finally:
        conn.close()

def get_eleves_by_classe_id(classe_id):
    """Récupère tous les élèves appartenant à une classe spécifique."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, nom_complet, annee_etude
        FROM eleves
        WHERE classe_id = ?
        ORDER BY nom_complet
    """, (classe_id,))
    eleves = cursor.fetchall()
    conn.close()
    return eleves

def add_or_update_note(eleve_id, enseignement_id, semestre, type_evaluation, note_value, coefficient=1.0, date_evaluation=None, commentaire=None):
    """Ajoute une nouvelle note ou met à jour une note existante."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO notes (eleve_id, enseignement_id, semestre, type_evaluation, note, coefficient, date_evaluation, commentaire)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(eleve_id, enseignement_id, semestre, type_evaluation) DO UPDATE SET
            note = excluded.note,
            coefficient = excluded.coefficient,
            date_evaluation = excluded.date_evaluation,
            commentaire = excluded.commentaire
        """, (eleve_id, enseignement_id, semestre, type_evaluation, note_value, coefficient, date_evaluation, commentaire))
        conn.commit()
        return True, "Note enregistrée/mise à jour avec succès."
    except sqlite3.Error as e:
        print(f"Erreur lors de l'enregistrement de la note: {e}")
        return False, f"Erreur: {e}"
    finally:
        conn.close()

def get_notes_for_display(enseignement_id, semestre):
    """
    Récupère les notes pour un enseignement et un semestre donnés,
    structurées par élève puis par type d'évaluation.
    Retourne un dictionnaire: {eleve_id: {type_evaluation: note_value, ...}, ...}
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT eleve_id, type_evaluation, note, coefficient
        FROM notes
        WHERE enseignement_id = ? AND semestre = ?
    """, (enseignement_id, semestre))
    
    notes_data = {}
    for row in cursor.fetchall():
        if row['eleve_id'] not in notes_data:
            notes_data[row['eleve_id']] = {}
        notes_data[row['eleve_id']][row['type_evaluation']] = {'note': row['note'], 'coefficient': row['coefficient']}
    conn.close()
    return notes_data

def import_professeurs_from_excel(file_path):
    """Importe des professeurs depuis un fichier Excel. Le fichier doit avoir exactement 1 colonne: nom_complet."""
    try:
        df = pd.read_excel(file_path)
        if len(df.columns) != 1:
            return False, "Erreur: Le fichier Excel doit contenir exactement 1 colonne (nom_complet)."

        conn = get_db_connection()
        cursor = conn.cursor()

        for _, row in df.iterrows():
            try:
                # add_professeur gère déjà l'unicité et l'insertion
                add_professeur(str(row[0]).strip()) # row[0] est le nom_complet
            except sqlite3.Error as e:
                conn.rollback()
                return False, f"Erreur lors de l'insertion d'un professeur: {e}"
        conn.commit()
        conn.close()
        return True, f"{len(df)} professeurs importés avec succès."
    except Exception as e:
        return False, f"Erreur lors de l'importation: {e}"

def import_eleves_from_excel(file_path):
    """
    Importe des élèves depuis un fichier Excel. Le fichier doit avoir exactement 10 colonnes,
    correspondant à la table 'eleves': nom_complet, date_naissance, sexe, classe_id,
    filiere_section, annee_etude, provenance, date_inscription, contact_parent.
    """
    try:
        df = pd.read_excel(file_path)
        if len(df.columns) != 9:
            return False, "Erreur: Le fichier doit contenir exactement 9 colonnes (nom_complet, date_naissance, sexe, classe_id, filiere_section, annee_etude, provenance, date_inscription, contact_parent)."
        
        # Vérifier que les classe_id existent (optionnel mais recommandé)
        conn = get_db_connection()
        cursor_check = conn.cursor()
        valid_classe_ids = {row['id'] for row in get_all_classes()} # Récupère les ID de classes valides

        for index, row_check in df.iterrows():
            classe_id_excel = row_check[3] # Colonne classe_id
            if pd.notna(classe_id_excel) and int(classe_id_excel) not in valid_classe_ids:
                conn.close()
                return False, f"Erreur à la ligne {index + 2} du fichier Excel: Classe ID '{classe_id_excel}' non valide ou non trouvée."

        conn = get_db_connection()
        cursor = conn.cursor()
        
        for _, row in df.iterrows():
            try:
                # L'ordre des colonnes doit correspondre à la nouvelle structure
                cursor.execute("""
                    INSERT INTO eleves (nom_complet, date_naissance, sexe, classe_id, filiere_section, annee_etude, provenance, date_inscription, contact_parent)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(row[0]), str(row[1]) if pd.notna(row[1]) else None, 
                    str(row[2]) if pd.notna(row[2]) else None, 
                    int(row[3]) if pd.notna(row[3]) else None, # classe_id
                    str(row[4]) if pd.notna(row[4]) else None, str(row[5]) if pd.notna(row[5]) else None, 
                    str(row[6]) if pd.notna(row[6]) else None, str(row[7]) if pd.notna(row[7]) else None, 
                    str(row[8]) if pd.notna(row[8]) else None
                ))
            except sqlite3.Error as e:
                conn.rollback()
                return False, f"Erreur lors de l'insertion d'un élève: {e}"
        
        conn.commit()
        conn.close()
        return True, f"{len(df)} élèves importés avec succès."
    except Exception as e:
        return False, f"Erreur lors de l'importation: {e}"

def delete_specific_note(eleve_id, enseignement_id, semestre, type_evaluation):
    """Supprime une note spécifique de la base de données."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            DELETE FROM notes
            WHERE eleve_id = ? AND enseignement_id = ? AND semestre = ? AND type_evaluation = ?
        """, (eleve_id, enseignement_id, semestre, type_evaluation))
        conn.commit()
        return True, "Note supprimée avec succès."
    except sqlite3.Error as e:
        print(f"Erreur lors de la suppression de la note spécifique: {e}")
        return False, f"Erreur: {e}"
    finally:
        conn.close()

def search_eleves(search_term):
    """Recherche des élèves par nom ou prénom."""
    conn = get_db_connection()
    cursor = conn.cursor()
    # Utilisation de LEFT JOIN pour inclure les élèves même s'ils n'ont pas de classe assignée
    # Recherche sur nom_complet
    cursor.execute("""
        SELECT e.id, e.nom_complet, c.nom_classe
        FROM eleves e
        LEFT JOIN classes c ON e.classe_id = c.id
        WHERE e.nom_complet LIKE ?
        ORDER BY e.nom_complet
    """, (f'%{search_term}%',))
    eleves = cursor.fetchall()
    conn.close()
    return eleves

def search_professeurs(search_term):
    """Recherche des professeurs par nom ou prénom."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, nom_complet
        FROM professeurs
        WHERE nom_complet LIKE ?
        ORDER BY nom_complet
    """, (f'%{search_term}%',))
    professeurs = cursor.fetchall()
    conn.close()
    return professeurs

def get_enseignements_for_professeur(prof_id):
    """Récupère les matières et classes enseignées par un professeur."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            m.nom_matiere, 
            c.nom_classe,
            e.coefficient_matiere,
            e.id AS enseignement_id -- Ajout de cette ligne
        FROM enseignements e
        JOIN matieres m ON e.matiere_id = m.id
        JOIN classes c ON e.classe_id = c.id
        WHERE e.professeur_id = ?
        ORDER BY c.nom_classe, m.nom_matiere
    """, (prof_id,))
    enseignements = cursor.fetchall()
    conn.close()
    return enseignements

# --- Fonctions pour les Statistiques ---

def get_total_students_count():
    """Retourne le nombre total d'élèves."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(id) FROM eleves")
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_total_professors_count():
    """Retourne le nombre total de professeurs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(id) FROM professeurs")
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_students_count_per_class():
    """Retourne le nombre d'élèves par classe."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.nom_classe, COUNT(e.id) as nombre_eleves
        FROM classes c
        LEFT JOIN eleves e ON c.id = e.classe_id
        GROUP BY c.id, c.nom_classe
        ORDER BY c.nom_classe
    """)
    counts = cursor.fetchall() # Liste de sqlite3.Row
    conn.close()
    return counts

def get_class_with_most_students():
    """Retourne la classe avec le plus d'élèves et son effectif."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.nom_classe, COUNT(e.id) as nombre_eleves
        FROM classes c
        LEFT JOIN eleves e ON c.id = e.classe_id
        GROUP BY c.id, c.nom_classe
        ORDER BY nombre_eleves DESC
        LIMIT 1
    """)
    result = cursor.fetchone() # sqlite3.Row ou None
    conn.close()
    return result

def get_total_subjects_count():
    """Retourne le nombre total de matières distinctes."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(id) FROM matieres")
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_average_by_class(classe_id, semestre="S1"): # Ajout du paramètre semestre, S1 par défaut
    """
    Calcule la moyenne générale pour chaque élève d'une classe donnée pour un semestre spécifique.
    Retourne une liste de tuples (nom_complet_eleve, moyenne_generale_eleve).
    La moyenne générale est la moyenne arithmétique des moyennes semestrielles de chaque matière.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    eleves_in_classe = get_eleves_by_classe_id(classe_id) # Réutilise la fonction existante
    performance_classe = []

    for eleve in eleves_in_classe:
        eleve_id = eleve['id']
        nom_complet_eleve = eleve['nom_complet']

        # Récupérer toutes les notes de cet élève pour cette classe et ce semestre
        # get_all_notes_for_eleve_in_classe_semestre retourne les notes avec nom_matiere, note, etc.
        notes_eleve_raw = get_all_notes_for_eleve_in_classe_semestre(eleve_id, classe_id, semestre)

        # Organiser les notes par enseignement_id pour calculer la moyenne par matière
        notes_by_enseignement = {}
        for note_row in notes_eleve_raw:
            ens_id = note_row['enseignement_id']
            if ens_id not in notes_by_enseignement:
                notes_by_enseignement[ens_id] = {
                    'notes_evaluations': [] # Liste des notes pour cette matière
                }
            notes_by_enseignement[ens_id]['notes_evaluations'].append(note_row['note'])

        sum_moyennes_semestrielles_matieres = 0
        count_matieres_avec_moyenne = 0

        for ens_id, data_matiere in notes_by_enseignement.items():
            if data_matiere['notes_evaluations']:
                moyenne_semestrielle_matiere = sum(data_matiere['notes_evaluations']) / len(data_matiere['notes_evaluations'])
                sum_moyennes_semestrielles_matieres += moyenne_semestrielle_matiere
                count_matieres_avec_moyenne += 1
        
        moyenne_generale_eleve = None
        if count_matieres_avec_moyenne > 0:
            moyenne_generale_eleve = sum_moyennes_semestrielles_matieres / count_matieres_avec_moyenne
        
        if moyenne_generale_eleve is not None: # On ajoute seulement si une moyenne a pu être calculée
            performance_classe.append((nom_complet_eleve, moyenne_generale_eleve))

    conn.close()
    return performance_classe

def get_top_bottom_average(semestre="S1"): # Ajout du paramètre semestre
    """
    Identifie l'élève avec la meilleure moyenne et celui avec la moins bonne moyenne
    sur l'ensemble de l'établissement pour un semestre donné.
    Retourne un dict: {'top': (nom, moyenne), 'bottom': (nom, moyenne)}
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    all_students_averages = []
    all_classes = get_all_classes()

    for classe in all_classes:
        classe_id = classe['id']
        # Réutiliser get_average_by_class pour obtenir les moyennes de chaque élève de la classe
        # Cette fonction retourne une liste de (nom_complet, moyenne_generale)
        averages_in_class = get_average_by_class(classe_id, semestre) 
        all_students_averages.extend(averages_in_class)

    if not all_students_averages:
        conn.close()
        return {'top': None, 'bottom': None}

    # Filtrer les moyennes None (au cas où certains élèves n'auraient aucune note)
    valid_averages = [student_avg for student_avg in all_students_averages if student_avg[1] is not None]

    if not valid_averages:
        conn.close()
        return {'top': None, 'bottom': None}

    # Trier par moyenne (la deuxième élément du tuple)
    # Pour le top, trier en ordre décroissant
    # Pour le bottom, trier en ordre croissant
    
    top_student = sorted(valid_averages, key=lambda x: x[1], reverse=True)[0]
    bottom_student = sorted(valid_averages, key=lambda x: x[1])[0]

    conn.close()
    return {'top': top_student, 'bottom': bottom_student}

if __name__ == '__main__':
    # Ce bloc s'exécute si on lance database.py directement
    # Utile pour initialiser la base de données manuellement si besoin
    create_tables()
    print(f"Base de données '{DATABASE_URL}' initialisée.")
    add_column_password()
    add_last_login_column_to_professors()
    affecter_mots_de_passe_aux_professeurs()
