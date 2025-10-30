import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
# import speech_recognition as sr  Import pour la reconnaissance vocale
from tkinter import filedialog
import database # Importation du module de base de données
from PIL import Image, ImageTk # Pour afficher le logo
import time # Import time for potential debugging delays
import os # Pour le redémarrage
import sys # Pour le redémarrage
import shutil # Pour la suppression de répertoire (rmtree)
import subprocess # Pour lancer le serveur Flask
import threading # Pour la saisie vocale non-bloquante
import uuid
import numpy as np # Pour la régression linéaire
# Imports pour la protection
import pathlib # Pour manipuler les chemins de fichiers de manière plus sûre
# Importer la fonction de génération de bulletins
import gen_bulletins
# Pour les statistiques et graphiques
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt # Bien que non utilisé directement, bonne pratique de l'avoir pour config style


# --- Définitions pour la protection ---
def get_application_root_path():
    """ Obtient le chemin racine de l'application (où se trouve l'exécutable ou le script principal)."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        # Si packagé par PyInstaller et exécuté depuis le bundle
        return str(pathlib.Path(sys.executable).parent.resolve())
    else:
        # En mode développement (exécution directe du script .py)
        return str(pathlib.Path(__file__).parent.resolve())

APPLICATION_ROOT_PATH = get_application_root_path()

# --- Nouveaux emplacements dans AppData\Roaming ---
DECEPTIVE_APP_DATA_PARENT_DIR = os.getenv('APPDATA')
if DECEPTIVE_APP_DATA_PARENT_DIR is None: # Fallback si APPDATA n'est pas défini
    DECEPTIVE_APP_DATA_PARENT_DIR = os.path.join(os.path.expanduser("~"), ".config") # Moins standard, mais un fallback

DECEPTIVE_APP_DATA_SUBDIR = "MicrosoftEdgeUpdateCache" # Nom du dossier "leurre" principal
BASE_PROTECTION_PATH = os.path.join(DECEPTIVE_APP_DATA_PARENT_DIR, DECEPTIVE_APP_DATA_SUBDIR)

MARKER_SUBDIR_NAME = ".app_integrity_check"      # Sous-dossier pour le marqueur
MARKER_FILE_DIR = os.path.join(BASE_PROTECTION_PATH, MARKER_SUBDIR_NAME)
MARKER_FILE_NAME = "init_state.dat"              # Nouveau nom pour le fichier marqueur
MARKER_FILE_PATH = os.path.join(MARKER_FILE_DIR, MARKER_FILE_NAME)
MARKER_CONTENT = f"sys_chk_pass_v1.1_{uuid.uuid4()}" # Contenu unique pour rendre plus difficile la copie

# Fichier leurre (créé par InnoSetup dans BASE_PROTECTION_PATH)
LEURRE_FILE_NAME = "diag_report.log" # Nouveau nom pour le fichier leurre
LEURRE_FILE_PATH = os.path.join(BASE_PROTECTION_PATH, LEURRE_FILE_NAME)

def read_marker_file():
    """Lit le contenu du fichier marqueur.
       Retourne le contenu ou None si le fichier n'existe pas ou erreur.
    """
    try:
        if not os.path.exists(MARKER_FILE_PATH):
            return None
        with open(MARKER_FILE_PATH, "r", encoding="utf-8") as f:
            content = f.read().strip()
        return content
    except Exception as e:
        # print(f"Erreur en lisant le fichier marqueur {MARKER_FILE_PATH}: {e}")
        return None
    
def _set_hidden_attribute(path):
    """Tente de définir l'attribut caché pour un fichier/dossier sous Windows."""
    if os.name == 'nt':
        try:
            import ctypes
            FILE_ATTRIBUTE_HIDDEN = 0x02
            ctypes.windll.kernel32.SetFileAttributesW(str(path), FILE_ATTRIBUTE_HIDDEN)
        except Exception as e_attr:
            print(f"Avertissement: Impossible de cacher {path}: {e_attr}")

def write_marker_file(parent_window_for_messagebox):
    """Écrit le contenu défini dans le fichier marqueur."""
    try:
        # S'assurer que le dossier de base pour la protection existe
        os.makedirs(BASE_PROTECTION_PATH, exist_ok=True)
        if os.name == 'nt': # Cacher le dossier de base sous Windows
            _set_hidden_attribute(BASE_PROTECTION_PATH)

        os.makedirs(MARKER_FILE_DIR, exist_ok=True)
        # Rendre le dossier caché sous Windows (si possible et pertinent)
        if os.name == 'nt':
            try:
                import ctypes
                FILE_ATTRIBUTE_HIDDEN = 0x02
                ctypes.windll.kernel32.SetFileAttributesW(MARKER_FILE_DIR, FILE_ATTRIBUTE_HIDDEN)
            except Exception as e_attr:
                print(f"Avertissement: Impossible de cacher le dossier {MARKER_FILE_DIR}: {e_attr}")

        with open(MARKER_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(MARKER_CONTENT)
        #print(f"Fichier marqueur '{MARKER_FILE_PATH}' écrit avec succès.")
        return True
    except PermissionError:
        messagebox.showerror("Erreur de Permission (NF01a)",
                             f"Impossible de créer ou modifier le fichier de configuration interne '{MARKER_FILE_NAME}'.\n"
                             f"Vérifiez les permissions du dossier : {MARKER_FILE_DIR}\n"
                             "L'application ne peut pas s'initialiser correctement.",
                             parent=parent_window_for_messagebox)
        return False
    except Exception as e:
        messagebox.showerror("Erreur Inattendue (NF01b)",
                             f"Erreur en écrivant le fichier de configuration interne '{MARKER_FILE_NAME}': {e}",
                             parent=parent_window_for_messagebox)
        return False

def check_leurre_exists():
    """Vérifie si le fichier leurre existe dans son emplacement dédié."""
    return os.path.exists(LEURRE_FILE_PATH)

def delete_application_directory(parent_window_for_messagebox):
    """Tente de supprimer le répertoire racine de l'application."""
    try:
        if os.path.exists(APPLICATION_ROOT_PATH):
            shutil.rmtree(APPLICATION_ROOT_PATH)
            print(f"Répertoire de l'application {APPLICATION_ROOT_PATH} supprimé avec succès.")
            return True
        return True # Si le dossier n'existait pas, c'est aussi un "succès" de nettoyage
    except Exception as e:
        messagebox.showerror("Erreur Critique de Nettoyage (NF02a)",
                             f"Impossible de supprimer complètement l'application du dossier :\n{APPLICATION_ROOT_PATH}\n\n"
                             f"Erreur: {e}\n\n"
                             "Veuillez supprimer manuellement ce dossier et réinstaller l'application.",
                             parent=parent_window_for_messagebox)
        return False

def delete_protection_data_directory(parent_window_for_messagebox):
    """Tente de supprimer le répertoire de données de protection dans AppData."""
    try:
        if os.path.exists(BASE_PROTECTION_PATH):
            shutil.rmtree(BASE_PROTECTION_PATH)
            print(f"Répertoire de données de protection {BASE_PROTECTION_PATH} supprimé avec succès.")
            return True
        return True # Si le dossier n'existait pas, c'est aussi un "succès" de nettoyage
    except Exception as e:
        messagebox.showerror("Erreur Critique de Nettoyage (NF02b)",
                             f"Impossible de supprimer complètement les données de configuration de l'application :\n{BASE_PROTECTION_PATH}\n\n"
                             f"Erreur: {e}\n\n"
                             "Veuillez vérifier manuellement ce dossier.",
                             parent=parent_window_for_messagebox)
        return False

def perform_startup_checks(app_instance_for_messagebox_parent):
    """Effectue les vérifications de première exécution et d'intégrité."""
    leurre_present = check_leurre_exists()
    marker_content_correct = read_marker_file() == MARKER_CONTENT

    if leurre_present:
        if marker_content_correct: # Cas 1 (OK)
            return True
        else: # Cas 2 (Première exécution légitime ou marqueur altéré)
            return write_marker_file(app_instance_for_messagebox_parent)
    else: # Leurre ABSENT
        if marker_content_correct: # Cas 3 (FRAUDE)
            messagebox.showerror("Accès Non Autorisé (Code NF02 - Fraude)",
                                 parent=app_instance_for_messagebox_parent)
            # Supprimer les données de protection ET le répertoire de l'application
            delete_protection_data_directory(app_instance_for_messagebox_parent)
            delete_application_directory(app_instance_for_messagebox_parent)
            return False
        else: # Cas 4 (Installation Incomplète/Non autorisée)
            messagebox.showerror("Installation Incomplète ou Non Autorisée (Code NF03)",
                                 "NoteFlow ne semble pas avoir été installé correctement.\n"
                                 "Veuillez exécuter le programme d'installation officiel.",
                                 parent=app_instance_for_messagebox_parent)
            return False


def resource_path(relative_path): # Utile pour PyInstaller et localiser les ressources
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class AppGestionNotes(tk.Tk):
    def __init__(self):
        super().__init__()

        
        self.withdraw() # Cacher la fenêtre principale pendant les vérifications

        # --- Vérification de la licence et du marqueur ---
        if not perform_startup_checks(self):
            print("CRITICAL: Application non autorisée à démarrer. Fermeture.")
            # Tenter de détruire la fenêtre principale si elle a été créée
            # self.destroy() ne fonctionne pas toujours bien ici si l'UI n'est pas encore affichée.
            # On va juste s'assurer que la boucle mainloop ne démarre pas.
            self.after(100, self.quit) # Quitter l'application proprement
            return # Arrêter l'initialisation du reste de l'UI

        # Si la vérification est OK, continuer l'initialisation de l'UI
        self._setup_ui()

        

    def _setup_ui(self):
        """Initialise l'interface utilisateur après les vérifications."""
        self.deiconify() # Rendre la fenêtre visible
        self._syncing_selection = False # Pour la synchronisation de la sélection

        # Initialisation de la base de données et création des tables
        database.create_tables()
        database.add_column_password()
        database.add_last_login_column_to_professors()
        database.affecter_mots_de_passe_aux_professeurs()

        # Définir l'icône de l'application
        try:
            icon_path = resource_path("exemplaire/app_icon.ico")
            self.iconbitmap(icon_path)
        except Exception as e:
            print(f"Erreur lors du chargement de l'icône de l'application: {e}")

        self.title("NoteFlow v2.0 by SLevel")
        self.geometry("800x600")

        # Création de la barre de menu
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        # Menu Fichier
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Fichier", menu=file_menu)
        file_menu.add_command(label="Déconnexion", command=self.logout)
        file_menu.add_command(label="Générer Bulletins (par Classe)", command=self.open_generate_bulletin_dialog) # Nouvelle option ici
        file_menu.add_command(label="Statistiques", command=self._show_statistics_view)
        file_menu.add_command(label="Redémarrer", command=self.restart_application)
        file_menu.add_command(label="Quitter", command=self.quit)

        # Menu Gestion
        gestion_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Gestion", menu=gestion_menu)
        gestion_menu.add_command(label="Professeurs", command=self.show_professeurs_view)
        gestion_menu.add_command(label="Définir les Matières", command=self.show_matieres_view)
        gestion_menu.add_command(label="Gestion des Classes", command=self.show_gestion_classes_view)
        gestion_menu.add_command(label="Élèves", command=self.show_eleves_view)
        gestion_menu.add_command(label="Notes", command=self.show_notes_view)


        self.file_menu = file_menu # Stocker pour activer/désactiver
        self.gestion_menu = gestion_menu  # Stocker pour activer/désactiver
    
        # Cadre principal pour afficher le contenu
        self.main_frame = ttk.Frame(self)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Affichage de l'accueil par défaut
        self.show_accueil()

        # Gérer la fermeture de la fenêtre
        self.protocol("WM_DELETE_WINDOW")


    def clear_main_frame(self):
        """Nettoie le contenu du cadre principal."""
        for w in self.main_frame.winfo_children():
            w.destroy()

    def show_accueil(self):
        self.clear_main_frame()
        self.update_idletasks()
        # Optionnel: Ajouter un utilisateur admin par défaut si aucun n'existe
        # Ceci est un bon endroit pour le faire une seule fois au démarrage de l'application.
        database.add_user_if_empty("Admin", "NoteFlow", "admin123", "admin")

        # Désactiver les menus au démarrage
        self.gestion_menu.entryconfig("Professeurs", state="disabled")
        self.gestion_menu.entryconfig("Définir les Matières", state="disabled")
        self.gestion_menu.entryconfig("Gestion des Classes", state="disabled")
        self.gestion_menu.entryconfig("Élèves", state="disabled")
        self.gestion_menu.entryconfig("Notes", state="disabled")

        # Désactiver aussi les options du menu Fichier qui nécessitent une connexion
        self.file_menu.entryconfig("Déconnexion", state="disabled")
        self.file_menu.entryconfig("Générer Bulletins (par Classe)", state="disabled")
        self.file_menu.entryconfig("Statistiques", state="disabled")

        # Cadre pour le logo et le formulaire de connexion
        accueil_content_frame = ttk.Frame(self.main_frame)
        accueil_content_frame.pack(pady=20, padx=20, expand=True)

        # Affichage du logo
        try:
            logo_path = resource_path("exemplaire/logo.png") # Assurez-vous que le chemin est correct
            logo_image = Image.open(logo_path)
            # Redimensionner le logo si nécessaire (optionnel)
            logo_image = logo_image.resize((300, 300), Image.Resampling.LANCZOS) 
            self.logo_tk_image = ImageTk.PhotoImage(logo_image)
            logo_label = ttk.Label(accueil_content_frame, image=self.logo_tk_image)
            logo_label.pack(pady=(0, 20)) # Espace en dessous du logo
        except FileNotFoundError:
            print(f"Logo non trouvé à {resource_path('exemplaire/logo.png')}. Affichage d'un texte à la place.")
            logo_label = ttk.Label(accueil_content_frame, text="[Logo Établissement]", font=("Arial", 14))
            logo_label.pack(pady=(0, 20))
        except Exception as e:
            print(f"Erreur lors du chargement du logo: {e}")
            logo_label = ttk.Label(accueil_content_frame, text="[Erreur Logo]", font=("Arial", 14))
            logo_label.pack(pady=(0, 20))
        

        login_form_frame = ttk.Frame(accueil_content_frame, padding="20")
        login_form_frame.pack()

        ttk.Label(login_form_frame, text="Nom:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.nom_entry = ttk.Entry(login_form_frame)
        self.nom_entry.grid(row=0, column=1, padx=5, pady=5)
        self.nom_entry.focus()

        ttk.Label(login_form_frame, text="Prénom:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.prenom_entry = ttk.Entry(login_form_frame)
        self.prenom_entry.grid(row=1, column=1, padx=5, pady=5)


        ttk.Label(login_form_frame, text="Mot de passe:").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        self.password_entry = ttk.Entry(login_form_frame, show="*")  # Masquer le mot de passe
        self.password_entry.grid(row=2, column=1, padx=5, pady=5)

        login_button = ttk.Button(login_form_frame, text="Se connecter", command=self.attempt_login)
        login_button.grid(row=3, column=1, pady=20)

        self.status_label = ttk.Label(accueil_content_frame, text="", foreground="red")
        self.status_label.pack()

    def attempt_login(self):
        nom = self.nom_entry.get()
        prenom = self.prenom_entry.get()
        password = self.password_entry.get()

        # TODO: Ajouter la logique de vérification du mot de passe ici.
        # Pour l'instant, on simule une connexion réussie si les champs sont remplis.
        if nom and prenom and password:
            if database.verify_user_password(nom, prenom, password): # Utilise la nouvelle fonction de database.py
                self.on_login_success()
            else:
                self.on_login_failure()
        else:
            self.status_label.config(text="Veuillez remplir tous les champs.")

    def on_login_success(self):
        self.clear_main_frame()

        # Activer les menus après la connexion
        self.gestion_menu.entryconfig("Professeurs", state="normal")
        self.gestion_menu.entryconfig("Définir les Matières", state="normal")
        self.gestion_menu.entryconfig("Gestion des Classes", state="normal")
        self.gestion_menu.entryconfig("Élèves", state="normal")
        self.gestion_menu.entryconfig("Notes", state="normal")

        # Activer aussi les options du menu Fichier
        self.file_menu.entryconfig("Déconnexion", state="normal")
        self.file_menu.entryconfig("Générer Bulletins (par Classe)", state="normal")
        self.file_menu.entryconfig("Statistiques", state="normal")

    # Afficher l'interface de recherche après la connexion
        self.show_search_interface_after_login()

    def show_search_interface_after_login(self):
        self.clear_main_frame()
        """Affiche l'interface de recherche après une connexion réussie."""
        welcome_label = ttk.Label(self.main_frame, text="Bienvenue sur NoteFlow !", font=("Arial", 16))
        welcome_label.pack(pady=20)

        # Barre de recherche
        search_frame = ttk.LabelFrame(self.main_frame, text="Rechercher", padding="10")
        search_frame.pack(pady=10, padx=10, fill="x")

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=40)
        self.search_entry.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        self.search_entry.bind("<KeyRelease>", self.update_search_results) # Recherche en temps réel
        self.search_entry.focus()

        self.search_type_var = tk.StringVar(value="eleve") # "eleve" ou "professeur"
        ttk.Radiobutton(search_frame, text="Élève", variable=self.search_type_var, value="eleve", command=self.clear_and_focus_search).grid(row=0, column=1, padx=(10,5), pady=5, sticky="w")
        ttk.Radiobutton(search_frame, text="Professeur", variable=self.search_type_var, value="professeur", command=self.clear_and_focus_search).grid(row=0, column=2, padx=5, pady=5, sticky="w")
        search_frame.columnconfigure(0, weight=1) # Permet au champ de recherche de s'étendre

        # Liste des résultats
        self.search_results_listbox = tk.Listbox(self.main_frame, height=10, width=60, exportselection=False)
        # Ne pas packer ici, update_search_results le fera si nécessaire
        self.search_results_listbox.bind("<Double-1>", self.on_search_result_select) # Sélection par double-clic
        self.search_results_map = {} # Maps display name to (ID, type)

        # Label pour les messages de statut de la recherche
        self.search_status_label = ttk.Label(self.main_frame, text="", foreground="black")
        self.search_status_label.pack(pady=(5,0))

    def clear_and_focus_search(self):
        """Efface les résultats de recherche, le champ de recherche et remet le focus."""
        self.search_var.set("")
        self.clear_search_results()
        self.search_entry.focus()

    def clear_search_results(self):
        """Efface les résultats de recherche et cache la liste."""
        self.search_results_listbox.delete(0, tk.END)
        self.search_results_listbox.pack_forget()
        self.search_results_map.clear()
        self.search_status_label.config(text="") # Effacer le message de statut

    def update_search_results(self, event=None):
        """Met à jour les résultats de recherche en fonction du texte saisi."""
        search_term = self.search_var.get().strip()
        search_type = self.search_type_var.get()
        self.clear_search_results()

        if not search_term or len(search_term) < 1: # Optionnel: seuil de caractères pour la recherche
            return

        if search_type == "eleve":
            results = database.search_eleves(search_term)
        elif search_type == "professeur":
            results = database.search_professeurs(search_term)
        else:
            return

        if results:
            for item in results:
                if search_type == "eleve":
                    display_name = f"{item['nom_complet']} (Classe: {item['nom_classe'] if item['nom_classe'] else 'Non assignée'})"
                elif search_type == "professeur":
                    display_name = f"{item['nom_complet']}"
                self.search_results_listbox.insert(tk.END, display_name)
                self.search_results_map[display_name] = (item['id'], search_type)
            self.search_results_listbox.pack(pady=(5,10), padx=20, fill="x", expand=False)
            self.search_status_label.config(text=f"{len(results)} résultat(s) trouvé(s). Double-cliquez pour voir les détails.")
        else:
            self.search_status_label.config(text="Aucun résultat trouvé.")

    def on_search_result_select(self, event=None): # event=None pour appel direct si besoin
        """Affiche les informations de l'élément sélectionné."""
        selection = self.search_results_listbox.curselection()
        if not selection:
            return

        selected_display_name = self.search_results_listbox.get(selection[0])
        item_data = self.search_results_map.get(selected_display_name)

        # Effacer la recherche AVANT de potentiellement détruire la listbox
        # et avant d'afficher les détails qui nettoieront le main_frame.
        self.clear_and_focus_search()

        if not item_data:
            messagebox.showerror("Erreur", "Erreur interne: Impossible de récupérer les informations.", parent=self)
            return
        
        item_id, item_type = item_data

        # Afficher les détails en fonction du type
        if item_type == "eleve":
            self.show_eleve_details(item_id)
        elif item_type == "professeur":
            self.show_professeur_details(item_id)

    def on_login_failure(self):
        self.status_label.config(text="Identifiants incorrects.", foreground="red")

    def logout(self):
        """Déconnecte l'utilisateur et retourne à l'écran d'accueil/connexion."""
        # Effacer les informations de l'utilisateur actuel si nécessaire (non implémenté ici)
        self.show_accueil() # Réaffiche l'écran de connexion et désactive les menus

    def restart_application(self):
        """Redémarre l'application."""
        python = sys.executable
        os.execl(python, python, *sys.argv)

    def show_eleves_view(self):
        self.clear_main_frame()

        # Cadre pour les boutons d'action
        controls_frame = ttk.LabelFrame(self.main_frame, text="Actions Élèves")
        controls_frame.pack(fill=tk.X, padx=10, pady=5)

        btn_add_eleve = ttk.Button(controls_frame, text="Ajouter Élève", command=self.open_add_eleve_dialog)
        btn_add_eleve.pack(side=tk.LEFT, padx=5, pady=5)

        btn_delete_eleve = ttk.Button(controls_frame, text="Supprimer Élève", command=self.delete_selected_eleve)
        btn_delete_eleve.pack(side=tk.LEFT, padx=5, pady=5)

        btn_import_eleves = ttk.Button(controls_frame, text="Importer Élèves (Excel)", command=self.import_eleves)
        btn_import_eleves.pack(side=tk.LEFT, padx=5, pady=5)

        btn_retour_recherche_eleves = ttk.Button(controls_frame, text="Retour à la Recherche", command=self.show_search_interface_after_login)
        btn_retour_recherche_eleves.pack(side=tk.RIGHT, padx=5, pady=5) # À droite pour le distinguer

        # Cadre pour le tableau des élèves
        tree_frame = ttk.Frame(self.main_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Définition des colonnes pour le Treeview des élèves
        eleves_columns = ("nom_complet", "filiere_section", "annee", "classe", "sexe", "provenance", "date_inscription", "contact_parent")
        self.eleves_tree = ttk.Treeview(tree_frame, columns=eleves_columns, show="headings")

        # Configuration des en-têtes
        self.eleves_tree.heading("nom_complet", text="Nom Complet")
        self.eleves_tree.heading("filiere_section", text="Filière/Section")
        self.eleves_tree.heading("annee", text="Année")
        self.eleves_tree.heading("classe", text="Classe")  # Nouvelle colonne
        self.eleves_tree.heading("sexe", text="Sexe")
        self.eleves_tree.heading("provenance", text="Provenance")
        self.eleves_tree.heading("date_inscription", text="Date d'inscription")
        self.eleves_tree.heading("contact_parent", text="Contact Parent") # Correction typo

        # Configuration de la largeur des colonnes
        self.eleves_tree.column("nom_complet", width=180, anchor=tk.W)
        self.eleves_tree.column("filiere_section", width=120, anchor=tk.W)
        self.eleves_tree.column("annee", width=80, anchor=tk.CENTER)
        self.eleves_tree.column("classe", width=100, anchor=tk.CENTER)  # Nouvelle colonne
        self.eleves_tree.column("sexe", width=60, anchor=tk.CENTER)
        self.eleves_tree.column("provenance", width=100, anchor=tk.W)
        self.eleves_tree.column("date_inscription", width=120, anchor=tk.CENTER)
        self.eleves_tree.column("contact_parent", width=150, anchor=tk.W)

        self.eleves_tree.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        # Ajout d'une barre de défilement verticale
        scrollbar_eleves = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.eleves_tree.yview)
        self.eleves_tree.configure(yscroll=scrollbar_eleves.set)
        scrollbar_eleves.pack(side=tk.RIGHT, fill=tk.Y)
         # Lier le double-clic à l'ouverture des détails de l'élève
        self.eleves_tree.bind("<Double-1>", self.on_eleve_double_click)
        # Charger les données des élèves
        self.load_eleves_data()

    def show_gestion_classes_view(self):
        self.clear_main_frame()
        self.update_idletasks()

        # --- Cadre principal divisé en deux (gauche pour classes, droite pour matières/profs de la classe) ---
        main_paned_window = ttk.PanedWindow(self.main_frame, orient=tk.HORIZONTAL)
        main_paned_window.pack(fill=tk.BOTH, expand=True)

        # --- Partie Gauche : Liste des Classes ---
        classes_frame = ttk.LabelFrame(main_paned_window, text="Liste des Classes", padding=10)
        main_paned_window.add(classes_frame, weight=1) # weight pour la répartition de l'espace

        # Boutons d'action pour les classes
        classes_actions_frame = ttk.Frame(classes_frame)
        classes_actions_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(classes_actions_frame, text="Ajouter Classe", command=self.open_add_classe_dialog).pack(side=tk.LEFT, padx=(0,5))
        ttk.Button(classes_actions_frame, text="Supprimer Classe", command=self.delete_selected_classe).pack(side=tk.LEFT)
        ttk.Button(classes_actions_frame, text="Retour Recherche", command=self.show_search_interface_after_login).pack(side=tk.RIGHT, padx=5)

        # Treeview pour les classes
        self.classes_tree = ttk.Treeview(classes_frame, columns=("nom_classe",), show="headings")
        self.classes_tree.heading("nom_classe", text="Nom de la Classe")
        self.classes_tree.column("nom_classe", width=200, anchor=tk.W)
        
        classes_scrollbar = ttk.Scrollbar(classes_frame, orient=tk.VERTICAL, command=self.classes_tree.yview)
        self.classes_tree.configure(yscrollcommand=classes_scrollbar.set)
        
        self.classes_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        classes_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.load_classes_data()
        self.classes_tree.bind("<<TreeviewSelect>>", self.on_classe_selected) # Pour charger les détails à droite

        # --- Partie Droite : Détails de la classe sélectionnée (Matières et Professeurs) ---
        self.details_classe_frame = ttk.LabelFrame(main_paned_window, text="Matières et Professeurs de la Classe", padding=10)
        main_paned_window.add(self.details_classe_frame, weight=2)

        # Label initial
        self.details_classe_label = ttk.Label(self.details_classe_frame, text="Sélectionnez une classe à gauche.")
        self.details_classe_label.pack(pady=10)

        # Cadre pour les actions sur les enseignements (sera affiché si une classe est sélectionnée)
        self.enseignements_actions_frame = ttk.Frame(self.details_classe_frame)
        # pack() sera appelé dans on_classe_selected

        ttk.Button(self.enseignements_actions_frame, text="Ajouter Matière/Prof", command=self.open_add_enseignement_dialog).pack(side=tk.LEFT, padx=(0,5))
        ttk.Button(self.enseignements_actions_frame, text="Modifier Professeur", command=self.open_edit_professeur_enseignement_dialog).pack(side=tk.LEFT, padx=(0,5))
        ttk.Button(self.enseignements_actions_frame, text="Retirer Matière", command=self.delete_selected_enseignement).pack(side=tk.LEFT)

        # Treeview pour les enseignements
        self.enseignements_tree = ttk.Treeview(self.details_classe_frame, columns=("matiere", "professeur"), show="headings")
        self.enseignements_tree.heading("matiere", text="Matière")
        self.enseignements_tree.heading("professeur", text="Professeur Assigné")
        self.enseignements_tree.column("matiere", width=150, anchor=tk.W)
        self.enseignements_tree.column("professeur", width=200, anchor=tk.W)
        
        enseignements_scrollbar = ttk.Scrollbar(self.details_classe_frame, orient=tk.VERTICAL, command=self.enseignements_tree.yview)
        self.enseignements_tree.configure(yscrollcommand=enseignements_scrollbar.set)
        
        # pack() sera appelé dans on_classe_selected
        # self.enseignements_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, pady=(5,0))
        # enseignements_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=(5,0))

        # Variable pour stocker l'ID de la classe sélectionnée
        self.selected_classe_id = None


    def show_professeurs_view(self):
        self.clear_main_frame() # Assurer le nettoyage du frame
        self.update_idletasks()
        # Cadre pour les boutons d'action
        controls_frame = ttk.LabelFrame(self.main_frame, text="Actions Professeurs")
        controls_frame.pack(fill=tk.X, padx=10, pady=5)
        btn_add_prof = ttk.Button(controls_frame, text="Ajouter Professeur", command=self.open_add_professeur_dialog_simple)
        btn_add_prof.pack(side=tk.LEFT, padx=5, pady=5)

        btn_delete_prof = ttk.Button(controls_frame, text="Supprimer Professeur", command=self.delete_selected_professeur)
        btn_delete_prof.pack(side=tk.LEFT, padx=5, pady=5)

        btn_import_prof = ttk.Button(controls_frame, text="Importer Professeurs (Excel)", command=self.import_professeurs)
        btn_import_prof.pack(side=tk.LEFT, padx=5, pady=5)

        btn_retour_recherche_profs = ttk.Button(controls_frame, text="Retour à la Recherche", command=self.show_search_interface_after_login)
        btn_retour_recherche_profs.pack(side=tk.RIGHT, padx=5, pady=5)

        # Cadre pour le tableau des professeurs
        # Les colonnes "Matière Enseignée" et "Classes Enseignées" sont retirées car gérées ailleurs
        tree_frame = ttk.Frame(self.main_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Définition des colonnes pour le Treeview des professeurs
        prof_columns = ("nom_prenom", "derniere_connexion") 
        self.professeurs_tree = ttk.Treeview(tree_frame, columns=prof_columns, show="headings")

        # Configuration des en-têtes
        self.professeurs_tree.heading("nom_prenom", text="Nom Complet")
        self.professeurs_tree.heading("derniere_connexion", text="Dernière Connexion")

        # Configuration de la largeur des colonnes
        self.professeurs_tree.column("nom_prenom", width=250, anchor=tk.W)
        self.professeurs_tree.column("derniere_connexion", width=150, anchor=tk.CENTER)

        self.professeurs_tree.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        # Ajout d'une barre de défilement verticale
        scrollbar_prof = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.professeurs_tree.yview)
        self.professeurs_tree.configure(yscroll=scrollbar_prof.set)
        scrollbar_prof.pack(side=tk.RIGHT, fill=tk.Y)

        # Lier le double-clic à l'ouverture des détails du professeur
        self.professeurs_tree.bind("<Double-1>", self.on_professeur_double_click)

        self.load_professeurs_data_simple()

    def import_professeurs(self):
        """Ouvre un dialogue pour sélectionner un fichier Excel et importer les professeurs."""
        file_path = tk.filedialog.askopenfilename(title="Sélectionner un fichier Excel", filetypes=[("Fichiers Excel", "*.xlsx")])
        if file_path:
            success, message = database.import_professeurs_from_excel(file_path)
            if success:
                messagebox.showinfo("Importation réussie", message, parent=self)
                self.load_professeurs_data_simple() # Rafraîchir la liste
            else:
                messagebox.showerror("Erreur d'importation", message, parent=self)
        else:
            messagebox.showinfo("Annulé", "Importation annulée.", parent=self)

    # -- Gestion des élèves

    def import_eleves(self):
        """Ouvre un dialogue pour sélectionner un fichier Excel et importer les élèves."""
        file_path = tk.filedialog.askopenfilename(title="Sélectionner un fichier Excel", filetypes=[("Fichiers Excel", "*.xlsx")])
        if file_path:
            success, message = database.import_eleves_from_excel(file_path)
            if success:
                messagebox.showinfo("Importation réussie", message, parent=self)
                self.load_eleves_data() # Rafraîchir la liste
            else:
                messagebox.showerror("Erreur d'importation", message, parent=self)
        else:
            messagebox.showinfo("Annulé", "Importation annulée.", parent=self)

    def load_eleves_data(self):  # Nouvelle méthode pour charger les élèves avec la classe
        """Charge et affiche les données des élèves dans le Treeview, avec la classe."""
        for item in self.eleves_tree.get_children():
            self.eleves_tree.delete(item)

        eleves = database.get_all_eleves_with_class() # Utilise la nouvelle fonction

        if eleves:
            for eleve_row in eleves:
                nom_complet = eleve_row['nom_complet'] # Utiliser nom_complet

    def show_matieres_view(self):
        self.clear_main_frame() # Nettoyage initial
        self.update_idletasks()

        # Cadre pour les boutons d'action
        controls_frame = ttk.LabelFrame(self.main_frame, text="Actions Matières")
        controls_frame.pack(fill=tk.X, padx=10, pady=5)

        btn_add_matiere = ttk.Button(controls_frame, text="Ajouter Matière", command=self.open_add_matiere_dialog)
        btn_add_matiere.pack(side=tk.LEFT, padx=5, pady=5)

        btn_delete_matiere = ttk.Button(controls_frame, text="Supprimer Matière", command=self.delete_selected_matiere)
        btn_delete_matiere.pack(side=tk.LEFT, padx=5, pady=5)

        btn_retour_recherche_matieres = ttk.Button(controls_frame, text="Retour à la Recherche", command=self.show_search_interface_after_login)
        btn_retour_recherche_matieres.pack(side=tk.RIGHT, padx=5, pady=5)

        # Cadre pour le tableau des matières
        tree_frame = ttk.Frame(self.main_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Définition des colonnes pour le Treeview des matières
        # Simplifié : ne montre que le nom de la matière. Les associations se font dans "Gestion des Classes"
        matieres_columns = ("nom_matiere",)
        self.matieres_tree = ttk.Treeview(tree_frame, columns=matieres_columns, show="headings")

        # Configuration des en-têtes
        self.matieres_tree.heading("nom_matiere", text="Nom de la Matière")

        # Configuration de la largeur des colonnes
        self.matieres_tree.column("nom_matiere", width=200, anchor=tk.W)

        self.matieres_tree.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        # Ajout d'une barre de défilement verticale
        scrollbar_matieres = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.matieres_tree.yview)
        self.matieres_tree.configure(yscroll=scrollbar_matieres.set)
        scrollbar_matieres.pack(side=tk.RIGHT, fill=tk.Y)
        self.load_matieres_data_simple()

    def show_notes_view(self):
        self.clear_main_frame()
        self.update_idletasks()

        # Panneau principal divisant la vue
        main_paned_window = ttk.PanedWindow(self.main_frame, orient=tk.HORIZONTAL)
        main_paned_window.pack(fill=tk.BOTH, expand=True)

        # --- Panneau de Gauche : Sélection Classe et Matière ---
        left_pane = ttk.Frame(main_paned_window, padding=5)
        main_paned_window.add(left_pane, weight=1)

        # Sélection Classe
        classe_select_frame = ttk.LabelFrame(left_pane, text="Classes")
        classe_select_frame.pack(fill=tk.X, pady=(0,10))
        
        self.notes_classe_listbox = tk.Listbox(classe_select_frame, exportselection=False, height=8)
        self.notes_classe_listbox.pack(fill=tk.X, expand=True, padx=5, pady=5)
        classes_db = database.get_all_classes()
        self.notes_classes_map = {} # id: nom
        for classe in classes_db:
            self.notes_classe_listbox.insert(tk.END, classe['nom_classe'])
            self.notes_classes_map[classe['nom_classe']] = classe['id']
        self.notes_classe_listbox.bind("<<ListboxSelect>>", self.on_notes_classe_selected)

        # Sélection Matière (Enseignement)
        matiere_select_frame = ttk.LabelFrame(left_pane, text="Matières Enseignées")
        matiere_select_frame.pack(fill=tk.X)

        self.notes_matiere_listbox = tk.Listbox(matiere_select_frame, exportselection=False, height=10)
        self.notes_matiere_listbox.pack(fill=tk.X, expand=True, padx=5, pady=5)
        self.notes_enseignements_map = {} # enseignement_id: objet enseignement complet
        self.notes_matiere_listbox.bind("<<ListboxSelect>>", self.on_notes_matiere_selected)

        # Bouton Retour à la recherche pour la vue des notes
        btn_retour_recherche_notes = ttk.Button(left_pane, text="Retour à la Recherche", command=self.show_search_interface_after_login)
        btn_retour_recherche_notes.pack(pady=10, fill=tk.X)

        # --- Panneau de Droite : Sélection Semestre et Tableau des Notes ---
        right_pane = ttk.Frame(main_paned_window, padding=5)
        main_paned_window.add(right_pane, weight=3)
        # Sélection Semestre
        semestre_frame = ttk.Frame(right_pane)
        semestre_frame.pack(fill=tk.X, pady=(0,10))
        ttk.Label(semestre_frame, text="Semestre :").pack(side=tk.LEFT, padx=(0,5))
        
        self.current_semestre_var = tk.StringVar(value="S1") # Semestre par défaut
        semestres = ["S1", "S2", "S3"] # Ou à récupérer/configurer ailleurs
        for i, sem_val in enumerate(semestres):
            rb = ttk.Radiobutton(semestre_frame, text=sem_val, variable=self.current_semestre_var, value=sem_val, command=self.load_notes_table)
            rb.pack(side=tk.LEFT, padx=5)
        
        # Le champ pour le coefficient de la matière est retiré car les coefficients ne sont plus utilisés.
        # coeff_matiere_frame = ttk.Frame(right_pane)
        # ... (lignes pour le coefficient de matière retirées)
        # self.coeff_matiere_var = tk.StringVar(value="1.0") # Retiré
        # self.coeff_matiere_entry = ... # Retiré
        # self.save_coeff_button = ... # Retiré

        # Tableau des notes (Treeview)
        notes_table_frame = ttk.LabelFrame(right_pane, text="Tableau des Notes")
        notes_table_frame.pack(fill=tk.BOTH, expand=True)

        # --- NOUVELLE STRUCTURE POUR GRILLE TYPE EXCEL ---
        grid_container = ttk.Frame(notes_table_frame)
        grid_container.pack(fill=tk.BOTH, expand=True)
        grid_container.grid_rowconfigure(1, weight=1)
        grid_container.grid_columnconfigure(1, weight=1)

        # --- Configuration du style pour l'espacement des lignes ---
        style = ttk.Style()
        ROW_HEIGHT = 24  # Hauteur de ligne plus standard pour un meilleur alignement
        style.configure("Treeview", rowheight=ROW_HEIGHT, font=('TkDefaultFont', 9))

        # Coin supérieur gauche
        corner = tk.Frame(grid_container, width=40, height=22)
        corner.grid(row=0, column=0, sticky="nsew")
        
        # En-têtes de colonne (Canvas pour le défilement)
        self.column_header_canvas = tk.Canvas(grid_container, height=22, relief="flat", highlightthickness=0)
        self.column_header_canvas.grid(row=0, column=1, sticky="ew")

        # --- Container pour les numéros de ligne afin d'ajouter un décalage vertical ---
        row_numbers_container = ttk.Frame(grid_container)
        row_numbers_container.grid(row=1, column=0, sticky="ns")
        row_numbers_container.grid_rowconfigure(1, weight=1) # Permet à la Listbox de s'étendre

        # Ce décalage (padding) correspond à la hauteur de l'en-tête du Treeview.
        # La valeur de 22px est empirique mais correspond à la hauteur des autres
        # widgets sur la ligne d'en-tête.
        header_padding_frame = ttk.Frame(row_numbers_container, height=22)
        header_padding_frame.pack(side=tk.TOP)
        header_padding_frame.pack_propagate(False) # Empêche le frame de se redimensionner

        # La Listbox pour les numéros de ligne, maintenant dans son container
        # On utilise une police standard pour un alignement plus prévisible.
        self.row_numbers_listbox = tk.Listbox(row_numbers_container, width=5, relief="flat", font=("TkDefaultFont", 9), activestyle="none", selectbackground="#E0E0E0", highlightthickness=0, borderwidth=0)
        self.row_numbers_listbox.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Barres de défilement
        v_scrollbar = ttk.Scrollbar(grid_container, orient=tk.VERTICAL)
        v_scrollbar.grid(row=1, column=2, sticky="ns")
        h_scrollbar = ttk.Scrollbar(grid_container, orient=tk.HORIZONTAL)
        h_scrollbar.grid(row=2, column=1, sticky="ew")

        # Définir les types d'évaluation qui seront les colonnes (après "Nom et Prénom")
        self.evaluation_types_direct = ["Interro 1", "Interro 2", "Interro 3", "Devoir 1", "Devoir 2"] # Types de notes directes
        self.calculated_columns_display = ["Moyenne Interro", "Moyenne Devoir", "Moyenne Semestrielle", "Rang"] # Colonnes calculées à afficher, "Moyenne Coeff." retirée
        
        notes_columns = ["nom_prenom"] + self.evaluation_types_direct + self.calculated_columns_display
        self.notes_table = ttk.Treeview(grid_container, columns=notes_columns, show="headings")

        self.notes_table.heading("nom_prenom", text="Nom et Prénom")
        self.notes_table.column("nom_prenom", width=180, anchor=tk.W)

        for eval_type in self.evaluation_types_direct:
            self.notes_table.heading(eval_type, text=eval_type)
            self.notes_table.column(eval_type, width=80, anchor=tk.CENTER)
        
        self.notes_table.heading("Moyenne Interro", text="Moy. Int.")
        self.notes_table.column("Moyenne Interro", width=70, anchor=tk.CENTER)
        self.notes_table.heading("Moyenne Devoir", text="Moy. Dev.")
        self.notes_table.column("Moyenne Devoir", width=70, anchor=tk.CENTER)
        self.notes_table.heading("Moyenne Semestrielle", text="Moy. Sem.")
        self.notes_table.column("Moyenne Semestrielle", width=70, anchor=tk.CENTER)
        self.notes_table.heading("Rang", text="Rang")
        self.notes_table.column("Rang", width=50, anchor=tk.CENTER)

        self.notes_table.grid(row=1, column=1, sticky="nsew")

        # --- SYNCHRONISATION DU DÉFILEMENT ---
        # Vertical
        def _sync_v_scroll(*args):
            self.notes_table.yview(*args)
            self.row_numbers_listbox.yview(*args)
        v_scrollbar.config(command=_sync_v_scroll)
        self.notes_table.config(yscrollcommand=v_scrollbar.set)
        self.row_numbers_listbox.config(yscrollcommand=v_scrollbar.set)

        # Horizontal
        def _sync_h_scroll(*args):
            self.notes_table.xview(*args)
            self.column_header_canvas.xview(*args)
        h_scrollbar.config(command=_sync_h_scroll)
        self.notes_table.config(xscrollcommand=h_scrollbar.set)
        self.column_header_canvas.config(xscrollcommand=h_scrollbar.set)

        # Molette de la souris pour le défilement vertical
        def _on_mouse_wheel(event):
            scroll_val = -1 if event.delta > 0 else 1
            self.notes_table.yview_scroll(scroll_val, "units")
            self.row_numbers_listbox.yview_scroll(scroll_val, "units")
            return "break"
        
        self.notes_table.bind("<MouseWheel>", _on_mouse_wheel)
        self.row_numbers_listbox.bind("<MouseWheel>", _on_mouse_wheel)

        # Appliquer un style visuel cohérent
        bg_color = style.lookup('TFrame', 'background')
        self.column_header_canvas.config(bg=bg_color)
        self.row_numbers_listbox.config(bg=bg_color)
        corner.config(bg=bg_color)

        # Cadre pour les actions supplémentaires (Export PDF, Bulletin)
        extra_actions_frame = ttk.Frame(right_pane)
        extra_actions_frame.pack(fill=tk.X, pady=(10,0))

        btn_export_pdf = ttk.Button(extra_actions_frame, text="Exporter en PDF", command=self.export_notes_pdf_placeholder)
        btn_export_pdf.pack(side=tk.LEFT, padx=5)

        # Remplacement de la saisie vocale par un éditeur rapide
        btn_quick_edit = ttk.Button(extra_actions_frame, text="Saisie Rapide", command=self.open_quick_note_editor)
        btn_quick_edit.pack(side=tk.LEFT, padx=5)

        # Variables pour stocker les sélections actuelles
        self.selected_notes_classe_id = None
        self.selected_notes_enseignement_id = None

        # Placeholder pour l'édition de cellule
        self.notes_table.bind("<Double-1>", self.on_notes_cell_double_click)

        # --- SYNCHRONISATION DE LA SÉLECTION ---
        self.notes_table.bind("<<TreeviewSelect>>", self.on_notes_table_select)
        self.row_numbers_listbox.bind("<<ListboxSelect>>", self.on_row_number_select)


    def on_notes_classe_selected(self, event):
        selection = self.notes_classe_listbox.curselection()
        if not selection:
            return
        selected_nom_classe = self.notes_classe_listbox.get(selection[0])
        self.selected_notes_classe_id = self.notes_classes_map.get(selected_nom_classe)

        # Charger les matières pour cette classe
        self.notes_matiere_listbox.delete(0, tk.END)
        self.notes_enseignements_map.clear()
        if self.selected_notes_classe_id:
            enseignements = database.get_enseignements_for_classe(self.selected_notes_classe_id)
            for ens in enseignements:
                # Pourrait afficher "Matière (Prof)" si prof_nom existe
                display_name = ens['nom_matiere']
                self.notes_matiere_listbox.insert(tk.END, display_name) # Affiche le nom de la matière
                self.notes_enseignements_map[ens['enseignement_id']] = ens # Stocke l'objet enseignement complet par son ID
        
        self.selected_notes_enseignement_id = None # Réinitialiser la matière sélectionnée
        self.clear_notes_table()

    def on_notes_matiere_selected(self, event):
        selection = self.notes_matiere_listbox.curselection()
        if not selection:
            return
        
        selected_display_name = self.notes_matiere_listbox.get(selection[0])
        
        self.selected_notes_enseignement_id = None # Réinitialiser
        # Parcourir les enseignements stockés pour la classe actuelle pour trouver celui qui correspond au nom sélectionné
        for ens_id_key, ens_obj_val in self.notes_enseignements_map.items():
            # sqlite3.Row (et dict) supportent l'accès par clé comme ens_obj_val['nom_matiere']
            if ens_obj_val['nom_matiere'] == selected_display_name and ens_obj_val['classe_id'] == self.selected_notes_classe_id:
                self.selected_notes_enseignement_id = ens_id_key # Stocker l'ID de l'enseignement
                break
        # La partie qui mettait à jour coeff_matiere_var, coeff_matiere_entry, save_coeff_button est retirée
        
        self.load_notes_table()

    def clear_notes_table(self):
        for item in self.notes_table.get_children():
            self.notes_table.delete(item)
        if hasattr(self, 'row_numbers_listbox'):
            self.row_numbers_listbox.delete(0, tk.END)
        if hasattr(self, 'column_header_canvas'):
            self.column_header_canvas.delete("all")
            self.column_header_canvas.xview_moveto(0) # Réinitialiser la position de défilement

    def _update_column_headers(self):
        """Dessine les en-têtes de colonne (A, B, C...) sur le canvas."""
        self.column_header_canvas.delete("all")
        total_width = 0
        style = ttk.Style()
        bg_color = style.lookup('TFrame', 'background')

        for i, col_id in enumerate(self.notes_table['columns']):
            col_width = self.notes_table.column(col_id, 'width')
            letter = chr(ord('A') + i)
            
            x0 = total_width
            x1 = total_width + col_width
            self.column_header_canvas.create_rectangle(x0, 0, x1, 22, fill=bg_color, outline="grey")
            self.column_header_canvas.create_text(x0 + col_width/2, 11, text=letter, anchor="center")
            total_width += col_width
        self.column_header_canvas.config(scrollregion=self.column_header_canvas.bbox("all"))

    def add_note_placeholder(self):
        print("Action: Ajouter une nouvelle note (placeholder)")
        # Ici, on ouvrira une nouvelle fenêtre ou un dialogue pour saisir les détails de la note

    def save_coefficient_matiere(self):
        # Cette fonction n'est plus nécessaire car les coefficients de matière ne sont plus gérés via l'UI.
        # On peut la laisser vide ou la supprimer si elle n'est appelée nulle part ailleurs.
        pass

    def export_notes_pdf_placeholder(self):
        if not self.selected_notes_classe_id or not self.selected_notes_enseignement_id:
            messagebox.showwarning("Sélection requise", "Veuillez sélectionner une classe et une matière.", parent=self)
            return
        
        self.export_notes_to_pdf()  # Appel direct à la méthode d'exportation

    def _show_statistics_view(self):
        """Affiche la vue des statistiques de l'établissement."""
        self.clear_main_frame() # Nettoie le contenu précédent du cadre principal

        self.statistics_frame = ttk.Frame(self.main_frame, padding="10") # Le parent est self.main_frame
        self.statistics_frame.pack(fill=tk.BOTH, expand=True) # Afficher le cadre des statistiques

        # --- Cadre pour les chiffres clés ---
        key_figures_frame = ttk.LabelFrame(self.statistics_frame, text="Chiffres Clés", padding="10")
        key_figures_frame.pack(pady=10, padx=10, fill="x")

        try:
            total_students = database.get_total_students_count()
            total_professors = database.get_total_professors_count()
            class_most_students_data = database.get_class_with_most_students()
            total_subjects = database.get_total_subjects_count()

            ttk.Label(key_figures_frame, text=f"Nombre total d'élèves : {total_students}", font=('Helvetica', 11)).pack(anchor="w", pady=2)
            ttk.Label(key_figures_frame, text=f"Nombre total de professeurs : {total_professors}", font=('Helvetica', 11)).pack(anchor="w", pady=2)
            ttk.Label(key_figures_frame, text=f"Nombre total de matières : {total_subjects}", font=('Helvetica', 11)).pack(anchor="w", pady=2)

            if class_most_students_data:
                class_name, num_students = class_most_students_data['nom_classe'], class_most_students_data['nombre_eleves']
                ttk.Label(key_figures_frame, text=f"Classe avec le plus d'élèves : {class_name} ({num_students} élèves)", font=('Helvetica', 11)).pack(anchor="w", pady=2)
            else:
                ttk.Label(key_figures_frame, text="Classe avec le plus d'élèves : N/A", font=('Helvetica', 11)).pack(anchor="w", pady=2)

        except Exception as e:
            messagebox.showerror("Erreur Statistiques", f"Erreur lors de la récupération des chiffres clés : {e}", parent=self.statistics_frame)
            ttk.Label(key_figures_frame, text="Erreur lors du chargement des données.", foreground="red").pack()

        # --- Cadre pour le graphique des effectifs par classe ---
        graph_frame = ttk.LabelFrame(self.statistics_frame, text="Effectif par Classe", padding="10")
        graph_frame.pack(pady=10, padx=10, fill="both", expand=True)

        try:
            students_per_class = database.get_students_count_per_class() # Liste de sqlite3.Row

            if students_per_class:
                class_names = [row['nom_classe'] for row in students_per_class]
                student_counts = [row['nombre_eleves'] for row in students_per_class]

                # Création de la figure et du subplot Matplotlib
                # Utiliser un style un peu plus moderne si disponible
                try:
                    plt.style.use('seaborn-v0_8-whitegrid') # Ou 'ggplot', 'seaborn-v0_8-pastel', etc.
                except:
                    pass # Utiliser le style par défaut si seaborn n'est pas là ou le style est inconnu

                fig = Figure(figsize=(8, 5), dpi=100) # Ajuster figsize pour la taille
                plot = fig.add_subplot(1, 1, 1)

                bars = plot.bar(class_names, student_counts, color='skyblue')
                plot.set_xlabel("Classes", fontsize=10)
                plot.set_ylabel("Nombre d'Élèves", fontsize=10)
                plot.set_title("Répartition des Élèves par Classe", fontsize=12, fontweight='bold')
                # Amélioration de la lisibilité des étiquettes de l'axe X
                plot.set_xticks(range(len(class_names))) # Définit les positions des ticks
                plot.set_xticklabels(class_names, rotation=45, ha="right", fontsize=8) # Définit les étiquettes avec rotation et alignement horizontal
                plot.tick_params(axis='y', labelsize=8)
                fig.tight_layout() # Ajuste automatiquement les paramètres du subplot pour donner un ajustement serré.

                # Ajouter les valeurs au-dessus des barres
                for bar in bars:
                    yval = bar.get_height()
                    plot.text(bar.get_x() + bar.get_width()/2.0, yval + 0.05 * max(student_counts) if max(student_counts) > 0 else 0.5, # Positionnement du texte
                              int(yval), # Afficher comme entier
                              ha='center', va='bottom', fontsize=8)

                # Intégration du graphique dans Tkinter
                canvas = FigureCanvasTkAgg(fig, master=graph_frame)
                canvas_widget = canvas.get_tk_widget()
                canvas_widget.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
                canvas.draw()
            else:
                ttk.Label(graph_frame, text="Aucune donnée d'effectif par classe disponible.", font=('Helvetica', 11)).pack(pady=20)

        except Exception as e:
            messagebox.showerror("Erreur Graphique", f"Erreur lors de la génération du graphique : {e}", parent=self.statistics_frame)
            print(f"Erreur lors de la génération du graphique : {e}")
            ttk.Label(graph_frame, text="Erreur lors du chargement du graphique.", foreground="red").pack()

        # --- Cadre pour le classement des élèves ---
        classement_frame = ttk.LabelFrame(self.statistics_frame, text="Classement des Élèves", padding="10")
        classement_frame.pack(pady=10, padx=10, fill="both")

        try:
            # Récupérer la moyenne générale de chaque élève
            # Supposons une fonction get_student_performance_by_class() qui retourne:
            # {classe_nom: [(nom_eleve1, moyenne1), (nom_eleve2, moyenne2), ...], ...}
            performance_data = self.get_student_performance_data() # Appel de la méthode pour préparer les données (voir définition plus bas)

            if performance_data:
                # Afficher les 5 premiers élèves et le dernier de chaque classe
                for classe_nom, eleves_performance in performance_data.items():
                    ttk.Label(classement_frame, text=f"Classe: {classe_nom}", font=('Helvetica', 12, 'bold')).pack(anchor="w", pady=(10, 5))
                    
                    # Trier les élèves par moyenne décroissante
                    sorted_eleves = sorted(eleves_performance, key=lambda x: x[1], reverse=True)

                    # Afficher les 5 premiers (ou moins s'il y en a moins de 5) avec moyenne >= 10
                    top_5 = [eleve for eleve in sorted_eleves if eleve[1] >= 10][:5]
                    if top_5:
                        ttk.Label(classement_frame, text="Top 5 (Moyenne ≥ 10):", font=('Helvetica', 11, 'underline')).pack(anchor="w")
                        for nom, moyenne in top_5:
                            ttk.Label(classement_frame, text=f"- {nom}: {moyenne:.2f}", font=('Helvetica', 10)).pack(anchor="w")
                    else:
                        ttk.Label(classement_frame, text="Aucun élève avec une moyenne supérieure ou égale à 10 dans cette classe.", font=('Helvetica', 10)).pack(anchor="w")

                    # Afficher le dernier élève (le dernier de la liste triée)
                    if sorted_eleves:
                        last_eleve = sorted_eleves[-1]
                        ttk.Label(classement_frame, text=f"Dernier de la classe:", font=('Helvetica', 11, 'underline')).pack(anchor="w", pady=(5, 0))
                        ttk.Label(classement_frame, text=f"- {last_eleve[0]}: {last_eleve[1]:.2f}", font=('Helvetica', 10)).pack(anchor="w")
                    else:
                        ttk.Label(classement_frame, text="Aucun élève classé dans cette classe.", font=('Helvetica', 10)).pack(anchor="w")

                # Afficher le premier et le dernier élève de l'établissement
                top_bottom_etablissement = self.get_top_and_bottom_students()
                if top_bottom_etablissement:
                    ttk.Label(classement_frame, text="--- Classement de l'Établissement ---", font=('Helvetica', 12, 'bold')).pack(anchor="w", pady=(20, 10))
                    if top_bottom_etablissement['top']:
                        top_nom, top_moyenne = top_bottom_etablissement['top']
                        ttk.Label(classement_frame, text=f"Meilleur Élève: {top_nom} ({top_moyenne:.2f})", font=('Helvetica', 11)).pack(anchor="w")
                    if top_bottom_etablissement['bottom']:
                        bottom_nom, bottom_moyenne = top_bottom_etablissement['bottom']
                        ttk.Label(classement_frame, text=f"Moins Bonne Moyenne: {bottom_nom} ({bottom_moyenne:.2f})", font=('Helvetica', 11)).pack(anchor="w")

            else:
                ttk.Label(classement_frame, text="Aucune donnée de performance élève disponible.", font=('Helvetica', 11)).pack(pady=20)

        except Exception as e:
            messagebox.showerror("Erreur Classement", f"Erreur lors de l'affichage du classement des élèves : {e}", parent=self.statistics_frame)
            print(f"Erreur lors de l'affichage du classement des élèves : {e}")
            ttk.Label(classement_frame, text="Erreur lors du chargement du classement.", foreground="red", font=('Helvetica', 11)).pack()

        # Bouton pour rafraîchir les statistiques (reste inchangé)
        refresh_button = ttk.Button(self.statistics_frame, text="Rafraîchir les Données", command=self._show_statistics_view)
        refresh_button.pack(pady=10)

    def get_student_performance_data(self):
        """Prépare les données de performance des élèves pour affichage."""
        classes_data = {}
        for classe in database.get_all_classes():
            classe_nom = classe['nom_classe']
            # Adaptez get_average_by_class pour retourner une liste de tuples (nom_eleve, moyenne)
            classes_data[classe_nom] = database.get_average_by_class(classe['id'])
        return classes_data

    def get_top_and_bottom_students(self):
        """Récupère le meilleur et le moins bon élève de l'établissement."""
        # Supposons une nouvelle fonction get_top_bottom_average() dans database.py
        return database.get_top_bottom_average() # Vous devrez créer cette fonction dans database.py

        # Bouton pour rafraîchir les statistiques
        refresh_button = ttk.Button(self.statistics_frame, text="Rafraîchir les Données", command=self._show_statistics_view)
        refresh_button.pack(pady=10)


    def export_notes_to_pdf(self):
        """Exporte les notes affichées dans le tableau vers un fichier PDF."""
        if not self.selected_notes_classe_id or not self.selected_notes_enseignement_id:
            messagebox.showwarning("Sélection requise", "Veuillez sélectionner une classe et une matière.", parent=self)
            return

        from reportlab.lib.pagesizes import letter, landscape
        from reportlab.pdfgen import canvas
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle
        import tempfile  # Pour un nom de fichier temporaire

        # Préparer les données du tableau pour le PDF
        headers = [self.notes_table.heading(col)['text'] for col in self.notes_table['columns']]
        data = [headers]  # Ajouter les en-têtes en première ligne

        for item in self.notes_table.get_children():
            values = self.notes_table.item(item)['values']
            data.append(values)

        # Nom du fichier PDF (avec un timestamp et un chemin vers le dossier "Documents")
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"notes_export_{timestamp}.pdf"
        output_dir = os.path.join(os.path.expanduser("~"), "Documents", "NoteFlow", "Exports") # dossier sous Documents
        os.makedirs(output_dir, exist_ok=True) # Créer le dossier s'il n'existe pas
        filepath = os.path.join(output_dir, filename)

        # Créer le PDF
        try:
            # Option 1: Garder en portrait mais ajuster les largeurs de colonnes plus finement
            # page_size = letter
            # Option 2: Passer en paysage pour plus de largeur
            page_size = landscape(letter)

            c = canvas.Canvas(filepath, pagesize=page_size)
            width, height = page_size # width sera plus grand si en paysage

            # Titre et informations
            title = "Fiche des Notes"
            c.setFont("Helvetica-Bold", 18)
            c.drawCentredString(width / 2.0, height - 50, title)

            # Informations sur la classe et la matière
            c.setFont("Helvetica", 12)
            classe_nom = next((k for k, v in self.notes_classes_map.items() if v == self.selected_notes_classe_id), "Classe Inconnue")
            matiere_nom = next((ens['nom_matiere'] for ens_id, ens in self.notes_enseignements_map.items() if ens_id == self.selected_notes_enseignement_id), "Matière Inconnue")
            semestre = self.current_semestre_var.get()
            infos_text = f"Classe: {classe_nom}, Matière: {matiere_nom}, Semestre: {semestre}"
            c.drawString(50, height - 80, infos_text)

            # Réduire la taille de la police pour le tableau si nécessaire
            style_table = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTSIZE', (0, 0), (-1, -1), 8), # Réduire la taille de la police ici (ex: 8)
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ])
            table = Table(data, repeatRows=1) # repeatRows=1 pour répéter l'en-tête sur chaque page
            table.setStyle(style_table)

            # Ajuster la largeur des colonnes si nécessaire
            # Tu as 1 (Nom) + 5 (Évals directes) + 4 (Moyennes/Rang) = 10 colonnes
            # Exemple de largeurs (en points, 1 pouce = 72 points)
            # La largeur disponible en mode paysage "letter" est d'environ 792 points (11 pouces) moins les marges.
            # Disons qu'on a environ 700 points utilisables.
            # Tu devras ajuster ces valeurs en fonction du nombre exact de colonnes et de leur contenu.
            if len(headers) == 10: # Si tu as bien 10 colonnes
                col_widths = [
                    width * 0.20,  # Nom et Prénom (20% de la largeur)
                    width * 0.07, width * 0.07, width * 0.07, width * 0.07, width * 0.07, # Notes directes (7% chacune)
                    width * 0.10, width * 0.10, width * 0.10, # Moyennes (10% chacune)
                    width * 0.08   # Rang (8%)
                ] # La somme des pourcentages doit être <= 1.0
            else: # Fallback si le nombre de colonnes change
                col_widths = [width / len(headers)] * len(headers) # Répartition égale
            
            table._argW = col_widths
            
            # Dessiner le tableau
            table.wrapOn(c, width - 80, height - 120) # Laisser des marges (40pt de chaque côté, 120pt en hauteur)
            table.drawOn(c, 40, 40) # Positionner le tableau (x, y du coin inférieur gauche)

            c.save()
            messagebox.showinfo("Exportation réussie", f"Les notes ont été exportées vers:\n{filepath}", parent=self)
        except Exception as e:
            messagebox.showerror("Erreur d'exportation", f"Une erreur s'est produite lors de l'exportation: {e}", parent=self)
    
    def open_generate_bulletin_dialog(self):
        """Ouvre un dialogue pour sélectionner les classes et le semestre pour la génération de bulletins."""
        # Vérifier si des classes existent
        classes_db_check = database.get_all_classes()
        if not classes_db_check:
            messagebox.showwarning("Aucune Classe", "Aucune classe n'est définie dans le système. Veuillez d'abord ajouter des classes.", parent=self)
            return
        
        dialog = tk.Toplevel(self)
        dialog.title("Générer Bulletins par Classe")
        dialog.geometry("400x400")
        dialog.transient(self)
        dialog.grab_set()

        # Centrer la fenêtre de dialogue par rapport à la fenêtre principale
        x_root = self.winfo_x()
        y_root = self.winfo_y()
        dialog.geometry(f"+{x_root + 100}+{y_root + 100}")

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        # Sélection Semestre
        ttk.Label(frame, text="Sélectionnez le Semestre:").pack(pady=5)
        semestres = ["S1", "S2", "S3"] # Assurez-vous que cela correspond à la DB
        semestre_var = tk.StringVar(value=semestres[0])
        semestre_combobox = ttk.Combobox(frame, values=semestres, textvariable=semestre_var, state="readonly")
        semestre_combobox.pack(pady=5)

        # Sélection Classes (Liste avec multi-sélection)
        ttk.Label(frame, text="Sélectionnez les Classes (Ctrl+clic pour multiple):").pack(pady=5)
        classes_frame = ttk.Frame(frame)
        classes_frame.pack(expand=True, fill=tk.BOTH)

        # Champ de saisie pour l'année scolaire
        ttk.Label(frame, text="Année Scolaire (ex: 2023-2024):").pack(pady=5)
        annee_scolaire_var = tk.StringVar()
        annee_scolaire_entry = ttk.Entry(frame, textvariable=annee_scolaire_var, width=20)
        annee_scolaire_entry.pack(pady=5)

        classes_listbox = tk.Listbox(classes_frame, selectmode=tk.MULTIPLE, exportselection=False)
        classes_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        classes_scrollbar = ttk.Scrollbar(classes_frame, orient=tk.VERTICAL, command=classes_listbox.yview)
        classes_listbox.configure(yscrollcommand=classes_scrollbar.set)
        classes_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        classes_db = database.get_all_classes()
        classes_map = {classe['nom_classe']: classe['id'] for classe in classes_db}
        for nom_classe in classes_map.keys():
            classes_listbox.insert(tk.END, nom_classe)

        def on_generate():
            selected_indices = classes_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("Aucune sélection", "Veuillez sélectionner au moins une classe.", parent=dialog)
                return
            
            annee_scolaire_saisie = annee_scolaire_entry.get().strip()
            if not annee_scolaire_saisie:
                messagebox.showwarning("Année Scolaire Manquante", "Veuillez entrer l'année scolaire.", parent=dialog)
                return  
            
            selected_semestre = semestre_var.get()
            selected_classe_ids = [classes_map[classes_listbox.get(i)] for i in selected_indices]

            dialog.destroy() # Fermer le dialogue

            # Lancer la génération pour chaque classe sélectionnée
            for classe_id in selected_classe_ids:
                success, message = gen_bulletins.generate_bulletin_for_class(classe_id, selected_semestre, annee_scolaire_saisie)
                if not success:
                    messagebox.showerror("Erreur Génération Bulletin", f"Erreur pour la classe ID {classe_id}: {message}", parent=self)
            
            messagebox.showinfo("Génération Terminée", "La génération des bulletins est terminée. Vérifiez le dossier 'bulletins'.", parent=self)

        # Bouton Générer
        btn_generate = ttk.Button(frame, text="Générer Bulletins", command=on_generate)
        btn_generate.pack(pady=10)

    def delete_note_placeholder(self):
        selected_item = self.notes_tree.focus() # Récupère l'élément sélectionné
        if selected_item:
            print(f"Action: Supprimer la note sélectionnée : {selected_item} (placeholder)")
            # Ici, on demandera confirmation et on supprimera la note de la DB et du Treeview
        else:
            print("Action: Supprimer une note - Aucune note sélectionnée (placeholder)")

    def delete_selected_eleve(self):
        selected_item = self.eleves_tree.focus() # Récupère l'élément sélectionné
       
        if not selected_item:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner un élève à supprimer.", parent=self)
            return

        # L'iid du Treeview est l'ID de l'élève (stocké comme string)
        eleve_id_to_delete = int(selected_item)
        
        # Récupérer le nom de l'élève pour la confirmation
        eleve_info = self.eleves_tree.item(selected_item, 'values')
        nom_eleve_selectionne = eleve_info[0] # Le nom complet est la première colonne

        if messagebox.askyesno("Confirmation", f"Êtes-vous sûr de vouloir supprimer l'élève '{nom_eleve_selectionne}' ?\nAttention : Toutes les notes associées à cet élève seront également supprimées.", parent=self):
            success, message = database.delete_eleve_by_id(eleve_id_to_delete)
            if success:
                messagebox.showinfo("Succès", message, parent=self)
                self.load_eleves_data() # Rafraîchir la liste des élèves
            else:
                messagebox.showerror("Erreur", message, parent=self)

        # L'iid du Treeview n'est pas directement l'ID de l'élève si non spécifié lors de l'insertion.
        # Il faut récupérer l'ID de l'élève autrement, par exemple en stockant l'ID dans une colonne cachée
        # ou en recherchant l'élève par son nom complet (moins fiable si doublons).
        # Pour l'instant, on va supposer que l'iid EST l'ID de l'élève (si on l'a inséré comme ça).
        # Si ce n'est pas le cas, cette partie doit être revue.
        # Dans load_eleves_data, nous n'avons pas explicitement défini l'iid.
        # Il faudrait le faire pour que cette fonction soit fiable.
        messagebox.showerror("Fonctionnalité Incomplète", "La suppression d'élève nécessite de stocker l'ID de l'élève dans le Treeview lors du chargement pour une suppression fiable. Cette partie est à finaliser.", parent=self)
        # TODO: S'assurer que l'iid du Treeview dans eleves_tree est bien l'ID de l'élève.

    def show_eleve_details(self, eleve_id):
        """Affiche les détails complets d'un élève et permet l'édition."""
        self.clear_main_frame()
        self.update_idletasks()
        eleve = database.get_eleve_details(eleve_id)
        if not eleve:
            messagebox.showerror("Erreur", f"Impossible de trouver les détails pour l'élève ID {eleve_id}", parent=self)
            self.show_search_interface_after_login()
            return

        # Cadre pour les informations de base (éditables)
        details_frame = ttk.LabelFrame(self.main_frame, text=f"Informations de l'Élève (ID: {eleve_id})", padding="10")
        details_frame.pack(pady=10, padx=10, fill="x")

        # Champs éditables pour les informations de base
        base_entries = {}
        base_labels_fields = {
            "Nom Complet:": ("nom_complet", eleve['nom_complet']),
            "Date de Naissance (AAAA-MM-JJ):": ("date_naissance", eleve['date_naissance']),
            "Sexe (M/F/Autre):": ("sexe", eleve['sexe']),
        }

        row_idx = 0
        for label_text, (field_key, current_value) in base_labels_fields.items():
            ttk.Label(details_frame, text=label_text).grid(row=row_idx, column=0, sticky="w", padx=5, pady=3)
            entry = ttk.Entry(details_frame, width=40)
            entry.insert(0, current_value if current_value else "")
            entry.grid(row=row_idx, column=1, sticky="ew", padx=5, pady=3)
            base_entries[field_key] = entry
            row_idx += 1

        # Sélection de la classe (ComboBox)
        ttk.Label(details_frame, text="Classe:").grid(row=row_idx, column=0, sticky="w", padx=5, pady=3)
        classes_db = database.get_all_classes()
        classes_map = {c['nom_classe']: c['id'] for c in classes_db}
        classe_names = [c['nom_classe'] for c in classes_db]
        classe_combobox = ttk.Combobox(details_frame, values=classe_names, state="readonly", width=37)
        classe_combobox.grid(row=row_idx, column=1, sticky="ew", padx=5, pady=3)
        
        # Sélectionner la classe actuelle de l'élève
        if eleve['nom_classe'] in classe_names:
            classe_combobox.set(eleve['nom_classe'])
        else:
             classe_combobox.set("") # Aucune sélection si classe non trouvée ou NULL

        details_frame.columnconfigure(1, weight=1)
        row_idx += 1

        # Cadre pour les informations d'inscription (éditables)
        inscription_frame = ttk.LabelFrame(self.main_frame, text="Informations d'Inscription (Modifiables)", padding="10")
        inscription_frame.pack(pady=10, padx=10, fill="x")

        inscription_entries = {}
        inscription_labels_fields = {
            "Filière/Section:": ("filiere_section", eleve['filiere_section']),
            "Année d'étude:": ("annee_etude", eleve['annee_etude']),
            "Provenance:": ("provenance", eleve['provenance']),
            "Date d'inscription (AAAA-MM-JJ):": ("date_inscription", eleve['date_inscription']),
            "Contact Parent:": ("contact_parent", eleve['contact_parent'])
        }

        row_idx_insc = 0
        for label_text, (field_key, current_value) in inscription_labels_fields.items():
            ttk.Label(inscription_frame, text=label_text).grid(row=row_idx_insc, column=0, sticky="w", padx=5, pady=3)
            entry = ttk.Entry(inscription_frame, width=40)
            entry.insert(0, current_value if current_value else "")
            entry.grid(row=row_idx_insc, column=1, sticky="ew", padx=5, pady=3)
            inscription_entries[field_key] = entry
            row_idx_insc += 1
        
        inscription_frame.columnconfigure(1, weight=1)

        # TODO: Affichage des moyennes (placeholder pour l'instant)
        moyennes_frame = ttk.LabelFrame(self.main_frame, text="Moyennes Semestrielles", padding="10")
        moyennes_frame.pack(pady=10, padx=10, fill="x")
        ttk.Label(moyennes_frame, text="L'affichage des moyennes sera implémenté ici.").pack()

        # Boutons d'action
        action_buttons_frame = ttk.Frame(self.main_frame, padding="10")
        action_buttons_frame.pack(fill="x")

        def save_changes():
            # Collecter les données des champs de base
            updated_base_data = {key: entry.get().strip() for key, entry in base_entries.items()}
            selected_classe_nom = classe_combobox.get()
            updated_base_data['classe_id'] = classes_map.get(selected_classe_nom) # Convertir le nom en ID

            # Collecter les données des champs d'inscription
            updated_inscription_data = {key: entry.get().strip() for key, entry in inscription_entries.items()}

            # Appeler les fonctions de mise à jour de la base de données
            success_base, message_base = database.update_eleve_details(eleve_id, updated_base_data)
            success_insc, message_insc = database.update_eleve_inscription_info(eleve_id, updated_inscription_data)

            if success_base and success_insc:
                messagebox.showinfo("Succès", "Informations de l'élève mises à jour.", parent=self)
                self.show_search_interface_after_login() # Retour à la recherche
            else:
                messagebox.showerror("Erreur", f"Échec de la mise à jour:\nBase: {message_base}\nInscription: {message_insc}", parent=self)

        ttk.Button(action_buttons_frame, text="Enregistrer Modifications", command=save_changes).pack(side=tk.LEFT, padx=5)
        ttk.Button(action_buttons_frame, text="Retour à la recherche", command=self.show_search_interface_after_login).pack(side=tk.LEFT, padx=5)

        # --- Cadre pour l'analyse de progression ---
        analysis_frame = ttk.LabelFrame(self.main_frame, text="Analyse de Progression", padding="10")
        analysis_frame.pack(pady=10, padx=10, fill="x")

        # Frame pour contenir les résultats, pour pouvoir le vider et le remplir
        results_display_frame = ttk.Frame(analysis_frame)
        results_display_frame.pack(fill="x", expand=True)

        def display_analysis():
            # Vider les anciens résultats
            for widget in results_display_frame.winfo_children():
                widget.destroy()
            
            ttk.Label(results_display_frame, text="Analyse en cours...").pack()
            self.update_idletasks() # Forcer l'affichage du message

            try:
                results = self._analyze_student_progress(eleve_id)
                
                # Vider le message "Analyse en cours..."
                for widget in results_display_frame.winfo_children():
                    widget.destroy()

                if not results:
                    ttk.Label(results_display_frame, text="Impossible de générer une analyse (données insuffisantes).").pack(anchor="w")
                    return

                for res in results:
                    tendance_color = "green"
                    if "positive" in res['tendance']:
                        tendance_color = "green"
                    elif "stable" in res['tendance']:
                        tendance_color = "blue"
                    elif "Régression" in res['tendance']:
                        tendance_color = "red"
                    
                    res_frame = ttk.Frame(results_display_frame)
                    res_frame.pack(anchor="w", fill="x", pady=2)
                    ttk.Label(res_frame, text=f"{res['matiere']}:", font=('Helvetica', 10, 'bold')).pack(side=tk.LEFT)
                    ttk.Label(res_frame, text=f"{res['tendance']}", foreground=tendance_color).pack(side=tk.LEFT, padx=5)
                    ttk.Label(res_frame, text=f"-> Recommandation: {res['recommandation']}", wraplength=400, justify=tk.LEFT).pack(side=tk.LEFT, padx=5)

            except Exception as e:
                # Vider le message "Analyse en cours..."
                for widget in results_display_frame.winfo_children():
                    widget.destroy()
                messagebox.showerror("Erreur d'Analyse", f"Une erreur est survenue : {e}", parent=self)
                ttk.Label(results_display_frame, text="Erreur lors de l'analyse.", foreground="red").pack(anchor="w")

        ttk.Button(analysis_frame, text="Lancer l'Analyse de Progression", command=display_analysis).pack(pady=(0, 10))

    def show_professeur_details(self, prof_id):
        """Affiche les détails d'un professeur et permet l'édition."""
        self.clear_main_frame()
        self.update_idletasks()
        prof = database.get_professeur_details(prof_id)
        if not prof:
            messagebox.showerror("Erreur", f"Impossible de trouver les détails pour le professeur ID {prof_id}", parent=self)
            self.show_search_interface_after_login() # Retour à la recherche
            return

        details_frame = ttk.LabelFrame(self.main_frame, text=f"Détails du Professeur (ID: {prof_id})", padding="10")
        details_frame.pack(pady=10, padx=10, fill="x")

        # Champ Nom Complet (éditable)
        ttk.Label(details_frame, text="Nom Complet:").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        prof_nom_complet_var = tk.StringVar(value=prof['nom_complet'])
        prof_nom_complet_entry = ttk.Entry(details_frame, textvariable=prof_nom_complet_var, width=40)
        prof_nom_complet_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        details_frame.columnconfigure(1, weight=1)

        # Affichage de la dernière connexion (non éditable)
        derniere_connexion_prof = prof['derniere_connexion'] if prof['derniere_connexion'] else "Jamais connecté via l'interface web"
        ttk.Label(details_frame, text="Dernière Connexion Web:").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        ttk.Label(details_frame, text=derniere_connexion_prof).grid(row=1, column=1, sticky="w", padx=5, pady=3)

        # Enseignements du professeur (non éditables ici)
        enseignements_frame = ttk.LabelFrame(self.main_frame, text="Matières et Classes Enseignées", padding="10")
        enseignements_frame.pack(pady=10, padx=10, fill="both", expand=True)

        enseignements = database.get_enseignements_for_professeur(prof_id)
        if enseignements:
            for ens in enseignements:
                ttk.Label(enseignements_frame, text=f"- {ens['nom_matiere']} en {ens['nom_classe']} (Coeff: {ens['coefficient_matiere']})").pack(anchor="w")
        else:
            ttk.Label(enseignements_frame, text="Ce professeur n'est assigné à aucun enseignement.").pack(anchor="w")

        # Boutons d'action
        action_buttons_frame = ttk.Frame(self.main_frame, padding="10")
        action_buttons_frame.pack(fill="x")

        def save_changes():
            new_nom_complet = prof_nom_complet_var.get().strip()
            if not new_nom_complet:
                 messagebox.showerror("Erreur de saisie", "Le nom complet ne peut pas être vide.", parent=self)
                 return

            success, message = database.update_professeur_details(prof_id, new_nom_complet)
            if success:
                messagebox.showinfo("Succès", "Nom du professeur mis à jour.", parent=self)
                self.show_search_interface_after_login() # Retour à la recherche
            else:
                messagebox.showerror("Erreur", f"Échec de la mise à jour: {message}", parent=self)

        ttk.Button(action_buttons_frame, text="Enregistrer Modifications", command=save_changes).pack(side=tk.LEFT, padx=5)
        ttk.Button(action_buttons_frame, text="Retour à la recherche", command=self.show_search_interface_after_login).pack(side=tk.LEFT, padx=5)

    def load_eleves_data(self):
        """Charge et affiche les données des élèves dans le Treeview, avec la classe."""
        for item in self.eleves_tree.get_children():
            self.eleves_tree.delete(item)

        eleves = database.get_all_eleves_with_class() # Utilise la nouvelle fonction

        if eleves:
            for eleve_row in eleves:
                nom_complet = eleve_row['nom_complet']
                filiere = eleve_row['filiere_section']
                annee = eleve_row['annee_etude']
                sexe = eleve_row['sexe']
                provenance = eleve_row['provenance']
                date_inscription = eleve_row['date_inscription']
                contact_parent = eleve_row['contact_parent']
                classe_nom = eleve_row['nom_classe'] if eleve_row['nom_classe'] else "Non assignée"

                eleve_db_id = eleve_row['id'] # ID de l'élève depuis la base de données

                self.eleves_tree.insert("", tk.END, 
                                        iid=str(eleve_db_id), # Utiliser l'ID de la DB comme iid
                                        values=(nom_complet, filiere, annee, classe_nom, sexe, provenance, date_inscription, contact_parent))

    def open_add_eleve_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter un Élève")
        dialog.geometry("450x400")  # Ajuster la taille au besoin
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        # Champs de saisie
        ttk.Label(frame, text="Nom Complet:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        nom_complet_entry = ttk.Entry(frame, width=30)
        nom_complet_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        
        # Sélection de la classe
        ttk.Label(frame, text="Classe:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        classes = database.get_all_classes()  # Récupérer les classes de la base
        classe_names = [classe['nom_classe'] for classe in classes]
        self.classes_map_dialog = {classe['nom_classe']: classe['id'] for classe in classes} # Pour mapper nom à ID
        classe_combobox = ttk.Combobox(frame, values=classe_names, state="readonly", width=27)
        classe_combobox.grid(row=2, column=1, padx=5, pady=5, sticky="ew")
        if classe_names:
            classe_combobox.current(0) # Sélectionner la première classe par défaut
        
        ttk.Label(frame, text="Date de naissance (AAAA-MM-JJ):").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        date_naissance_entry = ttk.Entry(frame, width=30)
        date_naissance_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(frame, text="Sexe (M/F/Autre):").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        sexe_entry = ttk.Entry(frame, width=10)
        sexe_entry.grid(row=4, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(frame, text="Filière/Section:").grid(row=5, column=0, padx=5, pady=5, sticky="w")
        filiere_entry = ttk.Entry(frame, width=30)
        filiere_entry.grid(row=5, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(frame, text="Année d'étude:").grid(row=6, column=0, padx=5, pady=5, sticky="w")
        annee_entry = ttk.Entry(frame, width=10)
        annee_entry.grid(row=6, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(frame, text="Provenance:").grid(row=7, column=0, padx=5, pady=5, sticky="w")
        provenance_entry = ttk.Entry(frame, width=30)
        provenance_entry.grid(row=7, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(frame, text="Date d'inscription (AAAA-MM-JJ):").grid(row=8, column=0, padx=5, pady=5, sticky="w")
        date_inscription_entry = ttk.Entry(frame, width=30)
        date_inscription_entry.grid(row=8, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(frame, text="Contact parent:").grid(row=9, column=0, padx=5, pady=5, sticky="w")
        contact_parent_entry = ttk.Entry(frame, width=30)
        contact_parent_entry.grid(row=9, column=1, padx=5, pady=5, sticky="ew")

        def on_submit():
            nom_complet = nom_complet_entry.get().strip()
            date_naissance = date_naissance_entry.get().strip()
            sexe = sexe_entry.get().strip()
            filiere = filiere_entry.get().strip()
            annee = annee_entry.get().strip()
            provenance = provenance_entry.get().strip()
            date_inscription = date_inscription_entry.get().strip()
            contact_parent = contact_parent_entry.get().strip()

            classe_nom = classe_combobox.get()
            classe_id = self.classes_map_dialog.get(classe_nom) # Récupérer l'ID de la classe
            if not nom_complet:
                messagebox.showerror("Erreur de saisie", "Le nom complet est obligatoire.", parent=dialog)
                return
            if not classe_id and classe_names: # Si des classes existent mais aucune n'est sélectionnée
                messagebox.showerror("Erreur de saisie", "Veuillez sélectionner une classe.", parent=dialog)
                return

            new_eleve_id = database.add_eleve_with_class(nom_complet, date_naissance, sexe, classe_id, filiere, annee, provenance, date_inscription, contact_parent)
            
            if new_eleve_id:
                messagebox.showinfo("Succès", f"Élève '{nom_complet}' ajouté avec succès.", parent=dialog)
                self.load_eleves_data() # Rafraîchir la liste des élèves
                dialog.destroy()
            else:
                messagebox.showerror("Erreur", "Une erreur s'est produite lors de l'ajout de l'élève.", parent=dialog)

        # Boutons et raccourcis (similaire à l'exemple précédent)
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=10, column=0, columnspan=2, pady=10, sticky="e")
        ttk.Button(btn_frame, text="Ajouter", command=on_submit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

    def load_professeurs_data_simple(self): # Cette méthode n'est pas modifiée, mais elle est appelée ailleurs
        """Charge et affiche les données des professeurs dans le Treeview."""
        for item in self.professeurs_tree.get_children():
            self.professeurs_tree.delete(item)

        professeurs = database.get_all_professeurs() # Pas de changement ici
        # get_all_professeurs retourne maintenant id, nom, prenom, contact
        if professeurs:
            for prof_row in professeurs:
                nom_complet = prof_row['nom_complet']
                derniere_connexion = prof_row['derniere_connexion'] if prof_row['derniere_connexion'] else "Jamais"
                self.professeurs_tree.insert("", tk.END, 
                                             iid=str(prof_row['id']), 
                                             values=(nom_complet, derniere_connexion))

    def open_add_professeur_dialog_simple(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter un Professeur")
        dialog.geometry("400x200") # Simplifié
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        ttk.Label(frame, text="Nom Complet:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        nom_complet_entry = ttk.Entry(frame, width=40)
        nom_complet_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        nom_complet_entry.focus()

        # Les champs pour classes et matière principale sont retirés

        def on_submit():
            nom_complet = nom_complet_entry.get().strip()
            if not nom_complet:
                messagebox.showerror("Erreur de saisie", "Le nom complet ne peut pas être vide.", parent=dialog)
                return

            # Appel à la fonction add_professeur simplifiée
            new_id = database.add_professeur(nom_complet)
            if new_id:
                messagebox.showinfo("Succès", f"Professeur '{nom_complet}' ajouté avec succès.", parent=dialog)
                self.load_professeurs_data_simple() # Rafraîchir la liste des professeurs
                dialog.destroy()
            else:
                messagebox.showerror("Erreur", "Une erreur s'est produite lors de l'ajout du professeur.", parent=dialog)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=1, column=0, columnspan=2, pady=10, sticky="e") # Ajuster la ligne car contact est retiré
        ttk.Button(btn_frame, text="Ajouter", command=on_submit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

    def delete_selected_professeur(self):
        selected_iid = self.professeurs_tree.focus()
        if not selected_iid:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner un professeur à supprimer.", parent=self)
            return

        prof_info = self.professeurs_tree.item(selected_iid, 'values')
        nom_prof_selectionne = prof_info[0] # Nom et Prénom

        if messagebox.askyesno("Confirmation", f"Êtes-vous sûr de vouloir supprimer le professeur '{nom_prof_selectionne}' ?\nLes notes associées à ce professeur ne seront plus liées à lui.", parent=self):
            success, message = database.delete_professeur_by_id(int(selected_iid))
            messagebox.showinfo("Résultat", message, parent=self)
            if success:
                self.load_professeurs_data_simple()
    
    def load_matieres_data_simple(self):
        """Charge et affiche les données des matières dans le Treeview."""
        # Nettoyer le Treeview
        for item in self.matieres_tree.get_children():
            self.matieres_tree.delete(item)

        matieres = database.get_all_matieres()
        # get_all_matieres retourne id, nom_matiere
        if matieres:
            for matiere_row in matieres:
                matiere_id = matiere_row['id']
                nom_matiere = matiere_row['nom_matiere']
                self.matieres_tree.insert("", tk.END, iid=str(matiere_id), values=(nom_matiere,))

    def open_add_matiere_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter une Matière")
        dialog.geometry("350x150")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        ttk.Label(frame, text="Nom de la matière:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        nom_entry = ttk.Entry(frame, width=40)
        nom_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        nom_entry.focus()

        def on_submit():
            nom = nom_entry.get().strip()
            if not nom:
                messagebox.showerror("Erreur de saisie", "Le nom de la matière ne peut pas être vide.", parent=dialog)
                return
            
            new_id = database.add_matiere(nom)
            if new_id:
                messagebox.showinfo("Succès", f"Matière '{nom}' ajoutée avec succès.", parent=dialog)
                self.load_matieres_data_simple() # Rafraîchir la liste
                dialog.destroy()
            else:
                messagebox.showerror("Erreur", f"La matière '{nom}' existe déjà ou une erreur s'est produite.", parent=dialog)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=1, column=0, columnspan=2, pady=10, sticky="e")
        ttk.Button(btn_frame, text="Ajouter", command=on_submit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

        dialog.bind("<Return>", lambda event: on_submit())
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def delete_selected_matiere(self):
        selected_iid = self.matieres_tree.focus() # Récupère l'iid de l'élément sélectionné
        if not selected_iid:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner une matière à supprimer.", parent=self)
            return

        nom_matiere_selectionnee = self.matieres_tree.item(selected_iid, 'values')[0]
        if messagebox.askyesno("Confirmation", f"Êtes-vous sûr de vouloir supprimer la matière '{nom_matiere_selectionnee}' ?\nAttention : Toutes les notes associées à cette matière seront également supprimées.", parent=self):
            success, message = database.delete_matiere_by_id(int(selected_iid)) # L'iid est l'ID de la matière
            messagebox.showinfo("Résultat", message, parent=self)
            if success:
                self.load_matieres_data_simple()

    # --- Méthodes pour la gestion des classes ---
    def load_classes_data(self):
        """Charge et affiche les données des classes dans le Treeview."""
        for item in self.classes_tree.get_children():
            self.classes_tree.delete(item)
        
        classes = database.get_all_classes()
        if classes:
            for classe_row in classes:
                self.classes_tree.insert("", tk.END, iid=str(classe_row['id']), values=(classe_row['nom_classe'],))

    def open_add_classe_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter une Classe")
        dialog.geometry("350x150")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        ttk.Label(frame, text="Nom de la classe:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        nom_entry = ttk.Entry(frame, width=40)
        nom_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        nom_entry.focus()

        def on_submit():
            nom = nom_entry.get().strip()
            if not nom:
                messagebox.showerror("Erreur de saisie", "Le nom de la classe ne peut pas être vide.", parent=dialog)
                return
            
            new_id = database.add_classe(nom)
            if new_id:
                messagebox.showinfo("Succès", f"Classe '{nom}' ajoutée avec succès.", parent=dialog)
                self.load_classes_data() # Rafraîchir la liste
                dialog.destroy()
            else:
                messagebox.showerror("Erreur", f"La classe '{nom}' existe déjà ou une erreur s'est produite.", parent=dialog)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=1, column=0, columnspan=2, pady=10, sticky="e")
        ttk.Button(btn_frame, text="Ajouter", command=on_submit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

    def delete_selected_classe(self):
        selected_iid = self.classes_tree.focus()
        if not selected_iid:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner une classe à supprimer.", parent=self)
            return
        nom_classe_selectionnee = self.classes_tree.item(selected_iid, 'values')[0]
        if messagebox.askyesno("Confirmation", f"Êtes-vous sûr de vouloir supprimer la classe '{nom_classe_selectionnee}' ?\nCela supprimera également tous les enseignements et notes associés à cette classe, et déliera les élèves de cette classe.", parent=self):
            success, message = database.delete_classe_by_id(int(selected_iid))
            messagebox.showinfo("Résultat", message, parent=self)
            if success:
                self.load_classes_data()

    def on_classe_selected(self, event):
        """Appelé lorsqu'une classe est sélectionnée dans le Treeview des classes."""
        selected_item = self.classes_tree.focus()
        if not selected_item:
            self.selected_classe_id = None
            self.details_classe_label.config(text="Sélectionnez une classe à gauche.")
            self.enseignements_actions_frame.pack_forget()
            self.enseignements_tree.pack_forget()
            self.enseignements_tree.yview_moveto(0) # Pour la scrollbar
            # Nettoyer le treeview des enseignements
            for i in self.enseignements_tree.get_children():
                self.enseignements_tree.delete(i)
            return

        self.selected_classe_id = int(selected_item) # L'iid est l'ID de la classe
        nom_classe = self.classes_tree.item(selected_item, "values")[0]
        self.details_classe_label.config(text=f"Matières pour la classe : {nom_classe}")
        
        # Afficher les contrôles et le treeview pour les enseignements
        self.enseignements_actions_frame.pack(fill=tk.X, pady=(0, 5))
        
        # Pour que la scrollbar s'affiche correctement avec le treeview
        # il faut les packer dans un frame parent ou s'assurer que le treeview est packé avant la scrollbar
        # et que la scrollbar est à droite du treeview.
        # Temporairement, on va juste packer le treeview. La scrollbar est déjà configurée.
        # Pour une meilleure gestion, on pourrait mettre le treeview et la scrollbar dans un sous-frame.
        self.enseignements_tree.pack(fill=tk.BOTH, expand=True, pady=(5,0))
        # La scrollbar est déjà packée à la création du widget, mais on s'assure qu'elle est visible
        # en packant son parent (details_classe_frame)

        self.load_enseignements_for_classe(self.selected_classe_id)

    def load_enseignements_for_classe(self, classe_id):
        """Charge et affiche les enseignements pour la classe donnée."""
        for item in self.enseignements_tree.get_children():
            self.enseignements_tree.delete(item)

        enseignements = database.get_enseignements_for_classe(classe_id)
        if enseignements:
            for ens in enseignements:
                prof_nom_complet = ens['prof_nom_complet'] if ens['prof_nom_complet'] else "Non assigné"
                self.enseignements_tree.insert("", tk.END, iid=str(ens['enseignement_id']), values=(ens['nom_matiere'], prof_nom_complet))

    def open_add_enseignement_dialog(self):
        if not self.selected_classe_id:
            messagebox.showwarning("Aucune classe sélectionnée", "Veuillez d'abord sélectionner une classe.", parent=self)
            return

        dialog = tk.Toplevel(self)
        dialog.title("Ajouter Matière/Professeur à la Classe")
        dialog.geometry("400x200")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        # Sélection Matière
        ttk.Label(frame, text="Matière:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        matieres_db = database.get_all_matieres()
        self.matieres_map_dialog = {m['nom_matiere']: m['id'] for m in matieres_db}
        matiere_names = [m['nom_matiere'] for m in matieres_db]
        matiere_combobox = ttk.Combobox(frame, values=matiere_names, state="readonly", width=37)
        matiere_combobox.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        if matiere_names: matiere_combobox.current(0)

        # Sélection Professeur (optionnel)
        ttk.Label(frame, text="Professeur:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        professeurs_db = database.get_all_professeurs()
        self.professeurs_map_dialog = {p['nom_complet']: p['id'] for p in professeurs_db}
        prof_names = ["(Aucun)"] + [p['nom_complet'] for p in professeurs_db] # Ajout de l'option (Aucun)
        prof_combobox = ttk.Combobox(frame, values=prof_names, state="readonly", width=37)
        prof_combobox.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        prof_combobox.current(0) # (Aucun) par défaut

        # Champ pour le coefficient de la matière
        ttk.Label(frame, text="Coefficient Matière:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        coeff_matiere_ens_entry = ttk.Entry(frame, width=10)
        coeff_matiere_ens_entry.grid(row=2, column=1, padx=5, pady=5, sticky="w")
        coeff_matiere_ens_entry.insert(0, "1.0") # Valeur par défaut

        def on_submit():
            selected_matiere_nom = matiere_combobox.get()
            selected_prof_nom = prof_combobox.get()

            if not selected_matiere_nom:
                messagebox.showerror("Erreur", "Veuillez sélectionner une matière.", parent=dialog)
                return

            matiere_id = self.matieres_map_dialog.get(selected_matiere_nom)
            professeur_id = self.professeurs_map_dialog.get(selected_prof_nom) if selected_prof_nom != "(Aucun)" else None

            try:
                coeff_matiere_val = float(coeff_matiere_ens_entry.get())
                if coeff_matiere_val <= 0:
                    messagebox.showerror("Erreur", "Le coefficient de la matière doit être positif.", parent=dialog)
                    return
            except ValueError:
                messagebox.showerror("Erreur", "Coefficient de matière invalide.", parent=dialog)
                return

            new_ens_id = database.add_enseignement(self.selected_classe_id, matiere_id, professeur_id, coeff_matiere_val)
            if new_ens_id:
                messagebox.showinfo("Succès", "Matière ajoutée à la classe.", parent=dialog)
                self.load_enseignements_for_classe(self.selected_classe_id)
                dialog.destroy()
            else:
                messagebox.showerror("Erreur", "Cette matière est déjà dans la classe ou une autre erreur s'est produite.", parent=dialog)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=10, sticky="e") # Ajuster row index
        ttk.Button(btn_frame, text="Ajouter", command=on_submit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

    def open_edit_professeur_enseignement_dialog(self):
        selected_ens_iid = self.enseignements_tree.focus()
        if not selected_ens_iid:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner une matière dans la liste de droite.", parent=self)
            return
        # Placeholder - à implémenter
        messagebox.showinfo("Info", "Fonctionnalité 'Modifier Professeur' à implémenter.", parent=self)
        print(f"Modifier professeur pour enseignement ID: {selected_ens_iid}")


    def delete_selected_enseignement(self):
        selected_ens_iid = self.enseignements_tree.focus()
        if not selected_ens_iid:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner une matière à retirer de la classe.", parent=self)
            return

        matiere_nom = self.enseignements_tree.item(selected_ens_iid, 'values')[0]
        if messagebox.askyesno("Confirmation", f"Êtes-vous sûr de vouloir retirer la matière '{matiere_nom}' de cette classe ?", parent=self):
            success, message = database.delete_enseignement(int(selected_ens_iid))
            messagebox.showinfo("Résultat", message, parent=self)
            if success:
                self.load_enseignements_for_classe(self.selected_classe_id)

    def load_notes_table(self):
        print(f"DEBUG load_notes_table: Classe ID: {self.selected_notes_classe_id}, Enseignement ID: {self.selected_notes_enseignement_id}, Semestre: {self.current_semestre_var.get()}")
        self.clear_notes_table()
        if not self.selected_notes_classe_id or not self.selected_notes_enseignement_id:
            print("DEBUG load_notes_table: ID classe ou enseignement manquant, arrêt.")
            return

        semestre = self.current_semestre_var.get()
        # Le coefficient de matière n'est plus récupéré ni utilisé ici.
        
        eleves_in_classe = database.get_eleves_by_classe_id(self.selected_notes_classe_id)
        notes_data_db = database.get_notes_for_display(self.selected_notes_enseignement_id, semestre)

        # Remplir les numéros de ligne
        if hasattr(self, 'row_numbers_listbox'):
            for i in range(1, len(eleves_in_classe) + 1):
                self.row_numbers_listbox.insert(tk.END, str(i))
            # Centrer le texte dans la listbox des numéros
            self.row_numbers_listbox.config(justify="center")

        all_eleves_moyennes_semestrielles = [] # Pour le calcul du rang, basé sur la moyenne semestrielle simple

        for eleve in eleves_in_classe:
            eleve_id = eleve['id']
            nom_prenom = eleve['nom_complet'] # Utilisation de nom_complet
            
            values_for_row = [nom_prenom]
            eleve_notes_specific = notes_data_db.get(eleve_id, {})

            interro_notes_valides = [] # Stocke les notes numériques des interros
            devoir_notes_valides = []  # Stocke les notes numériques des devoirs

            for eval_type in self.evaluation_types_direct:
                note_info = eleve_notes_specific.get(eval_type) # C'est un dict {'note': N, 'coefficient': C} ou None
                current_note_display = ""
                if note_info:
                    current_note_display = f"{note_info['note']:.2f}"
                    note_val = note_info['note'] # Le coefficient de l'évaluation n'est plus utilisé
                    if eval_type.startswith("Interro"):
                        interro_notes_valides.append(note_val)
                    elif eval_type.startswith("Devoir"):
                        devoir_notes_valides.append(note_val)
                values_for_row.append(current_note_display)
            
            # Calcul Moyenne Interro (arithmétique simple)
            moyenne_interro = sum(interro_notes_valides) / len(interro_notes_valides) if interro_notes_valides else None
            values_for_row.append(f"{moyenne_interro:.2f}" if moyenne_interro is not None else "")

            # Calcul Moyenne Devoir (arithmétique simple)
            moyenne_devoir = sum(devoir_notes_valides) / len(devoir_notes_valides) if devoir_notes_valides else None
            values_for_row.append(f"{moyenne_devoir:.2f}" if moyenne_devoir is not None else "")

            # Calcul Moyenne Semestrielle (avant coeff matière)
            moyenne_semestrielle = None
            notes_pour_moyenne_sem_affichage = []
            if moyenne_interro is not None:
                notes_pour_moyenne_sem_affichage.append(moyenne_interro)
            
            # Récupérer les notes individuelles de devoir pour ce calcul
            # eleve_notes_specific est {type_evaluation: {'note': N, 'coefficient': C}}
            devoir1_note_obj = eleve_notes_specific.get("Devoir 1")
            devoir2_note_obj = eleve_notes_specific.get("Devoir 2")
            if devoir1_note_obj and devoir1_note_obj['note'] is not None:
                notes_pour_moyenne_sem_affichage.append(devoir1_note_obj['note'])
            if devoir2_note_obj and devoir2_note_obj['note'] is not None:
                notes_pour_moyenne_sem_affichage.append(devoir2_note_obj['note'])

            if notes_pour_moyenne_sem_affichage:
                moyenne_semestrielle = sum(notes_pour_moyenne_sem_affichage) / len(notes_pour_moyenne_sem_affichage)
            values_for_row.append(f"{moyenne_semestrielle:.2f}" if moyenne_semestrielle is not None else "")

            # La colonne "Moyenne Coeff." a été retirée, donc on n'ajoute plus sa valeur à values_for_row
            
            all_eleves_moyennes_semestrielles.append({'eleve_id': eleve_id, 'moyenne_semestrielle': moyenne_semestrielle if moyenne_semestrielle is not None else -1.0})

            values_for_row.append("") # Placeholder pour Rang
            
            # L'iid du Treeview peut être l'ID de l'élève pour faciliter la récupération
            self.notes_table.insert("", tk.END, iid=str(eleve_id), values=tuple(values_for_row))
        
        # Calcul et attribution des Rangs
        if all_eleves_moyennes_semestrielles:
            # Trier par moyenne_semestrielle décroissante (meilleur en premier)
            all_eleves_moyennes_semestrielles.sort(key=lambda x: x['moyenne_semestrielle'], reverse=True)
            dense_rank_val = 0
            last_moyenne_for_rank = -2.0 # Valeur initiale improbable
            for data_rang in all_eleves_moyennes_semestrielles:
                rang_display = ""
                # On ne classe que ceux qui ont une moyenne valide (>=0)
                if data_rang['moyenne_semestrielle'] >= 0: # Utilise la moyenne semestrielle pour le rang
                    if data_rang['moyenne_semestrielle'] != last_moyenne_for_rank:
                        dense_rank_val += 1
                        last_moyenne_for_rank = data_rang['moyenne_semestrielle']
                    rang_display = str(dense_rank_val)
                else:
                    rang_display = "N/A" # Non applicable si pas de moyenne
                
                # Mettre à jour la colonne "Rang" pour l'élève correspondant dans le Treeview
                # L'iid du Treeview est l'ID de l'élève (str(eleve_id))
                eleve_id_str = str(data_rang['eleve_id'])
                if self.notes_table.exists(eleve_id_str): # Vérifier si l'item existe
                    self.notes_table.set(eleve_id_str, "Rang", rang_display)
        
        # Mettre à jour les en-têtes de colonne après un court délai pour que les largeurs soient calculées
        self.after(50, self._update_column_headers)

    def trigger_cell_edit(self, item_iid, column_index):
        """Crée un widget d'édition pour une cellule spécifique et gère la navigation."""
        # S'assurer que la cellule est visible et sélectionnée
        self.notes_table.see(item_iid)
        self.notes_table.focus(item_iid)
        self.notes_table.selection_set(item_iid)

        # Obtenir les coordonnées de la cellule pour y placer l'Entry
        column_id_str = f"#{column_index + 1}"
        x, y, width, height = self.notes_table.bbox(item_iid, column_id_str)
        
        current_value = self.notes_table.item(item_iid, "values")[column_index]

        # Créer un widget Entry temporaire pour l'édition
        entry_edit = ttk.Entry(self.notes_table, width=width//7)
        entry_edit.place(x=x, y=y, width=width, height=height)
        entry_edit.insert(0, current_value)
        entry_edit.select_range(0, tk.END)
        entry_edit.focus()

        def _save_and_navigate(direction=None):
            new_value_str = entry_edit.get().strip()
            entry_edit.destroy()

            eleve_id = int(item_iid)
            type_evaluation_col_name = self.evaluation_types_direct[column_index - 1]

            # Logique de sauvegarde
            try:
                if not new_value_str:
                    database.delete_specific_note(
                        eleve_id, self.selected_notes_enseignement_id,
                        self.current_semestre_var.get(), type_evaluation_col_name
                    )
                else:
                    new_value_float = float(new_value_str)
                    if not (0 <= new_value_float <= 20):
                        messagebox.showerror("Erreur de saisie", "La note doit être un nombre entre 0 et 20.", parent=self)
                        self.load_notes_table()
                        return
                    database.add_or_update_note(
                        eleve_id, self.selected_notes_enseignement_id,
                        self.current_semestre_var.get(), type_evaluation_col_name, new_value_float
                    )
            except ValueError:
                messagebox.showerror("Erreur de saisie", "Veuillez entrer un nombre valide pour la note.", parent=self)
                self.load_notes_table()
                return
            except Exception as e:
                messagebox.showerror("Erreur d'enregistrement", str(e), parent=self)
                self.load_notes_table()
                return

            # Si pas de navigation, on recharge simplement et on s'arrête
            if not direction:
                self.load_notes_table()
                return

            # Calcul de la prochaine cellule pour la navigation
            items = self.notes_table.get_children()
            try:
                current_row_idx = items.index(item_iid)
            except ValueError:
                self.load_notes_table()
                return

            num_rows = len(items)
            num_eval_cols = len(self.evaluation_types_direct)
            
            next_row_idx, next_col_idx = current_row_idx, column_index

            if direction == "down":
                next_row_idx = min(current_row_idx + 1, num_rows - 1)
            elif direction == "up":
                next_row_idx = max(current_row_idx - 1, 0)
            elif direction in ("right", "tab"):
                if column_index < num_eval_cols:
                    next_col_idx += 1
                elif current_row_idx + 1 < num_rows:
                    next_row_idx += 1
                    next_col_idx = 1
                else: # Dernière cellule, pas de navigation
                    self.load_notes_table(); return
            elif direction in ("left", "shifttab"):
                if column_index > 1:
                    next_col_idx -= 1
                elif current_row_idx > 0:
                    next_row_idx -= 1
                    next_col_idx = num_eval_cols
                else: # Première cellule, pas de navigation
                    self.load_notes_table(); return

            next_item_iid = items[next_row_idx]
            
            # Recharger la table puis déclencher l'édition sur la nouvelle cellule
            self.load_notes_table()
            self.after(10, lambda: self.trigger_cell_edit(next_item_iid, next_col_idx))

        def _cancel_edit():
            entry_edit.destroy()

        entry_edit.bind("<Return>", lambda e: _save_and_navigate("down"))
        entry_edit.bind("<Tab>", lambda e: _save_and_navigate("tab"))
        entry_edit.bind("<Shift-Tab>", lambda e: _save_and_navigate("shifttab"))
        entry_edit.bind("<Up>", lambda e: _save_and_navigate("up"))
        entry_edit.bind("<Down>", lambda e: _save_and_navigate("down"))
        entry_edit.bind("<Left>", lambda e: _save_and_navigate("left"))
        entry_edit.bind("<Right>", lambda e: _save_and_navigate("right"))
        entry_edit.bind("<FocusOut>", lambda e: _save_and_navigate(None)) # Sauvegarde sans naviguer
        entry_edit.bind("<Escape>", lambda e: _cancel_edit())

    def on_notes_cell_double_click(self, event):
        """Gère le double-clic sur une cellule de note pour l'édition."""
        region = self.notes_table.identify_region(event.x, event.y)
        if region != "cell":
            return

        column_id_str = self.notes_table.identify_column(event.x)
        column_index = int(column_id_str.replace('#', '')) - 1
        if not (0 < column_index <= len(self.evaluation_types_direct)):
            return

        item_iid = self.notes_table.focus()
        if item_iid:
            self.trigger_cell_edit(item_iid, column_index)

    def on_notes_table_select(self, event=None):
        """Synchronise la sélection du Treeview vers la Listbox des numéros de ligne."""
        if self._syncing_selection:
            return
        self._syncing_selection = True
        try:
            self.row_numbers_listbox.selection_clear(0, tk.END)
            all_items = self.notes_table.get_children('')
            for iid in self.notes_table.selection():
                try:
                    idx = all_items.index(iid)
                    self.row_numbers_listbox.selection_set(idx)
                    self.row_numbers_listbox.activate(idx)
                except ValueError:
                    pass # L'élément n'est pas dans la liste, ignorer
        finally:
            self._syncing_selection = False

    def on_row_number_select(self, event=None):
        """Synchronise la sélection de la Listbox des numéros vers le Treeview."""
        if self._syncing_selection:
            return
        self._syncing_selection = True
        try:
            selected_indices = self.row_numbers_listbox.curselection()
            self.notes_table.selection_set([]) # Effacer la sélection actuelle
            if selected_indices:
                all_items = self.notes_table.get_children('')
                iids_to_select = []
                for idx in selected_indices:
                    if idx < len(all_items):
                        iids_to_select.append(all_items[idx])
                
                if iids_to_select:
                    self.notes_table.selection_set(iids_to_select)
                    self.notes_table.focus(iids_to_select[0])
                    self.notes_table.see(iids_to_select[0])
        finally:
            self._syncing_selection = False

    def on_eleve_double_click(self, event):
        """Gère le double-clic sur un élève dans la liste des élèves."""
        selected_item_iid = self.eleves_tree.focus()
        if not selected_item_iid:
            return
        eleve_id = int(selected_item_iid) # L'iid est l'ID de l'élève
        self.show_eleve_details(eleve_id)
    
    def open_quick_note_editor(self):
        """Ouvre une fenêtre pour la saisie rapide des notes par commandes."""
        if not self.selected_notes_classe_id or not self.selected_notes_enseignement_id:
            messagebox.showwarning("Sélection requise", "Veuillez sélectionner une classe et une matière.", parent=self)
            return

        dialog = tk.Toplevel(self)
        dialog.title("Saisie Rapide des Notes")
        dialog.geometry("450x200")
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding="10")
        frame.pack(expand=True, fill=tk.BOTH)

        ttk.Label(frame, text="Entrez votre commande :").pack(anchor="w")
        
        command_entry = ttk.Entry(frame, width=50)
        command_entry.pack(fill="x", pady=5)
        command_entry.focus()

        help_text = (
            "Syntaxe (séparer par des ';') :\n"
            "  • Unitaire : B1=12\n"
            "  • Multiple : B2=13; C2=15.5\n"
            "  • Ligne complète : *1=14;15;16;12;11"
        )
        ttk.Label(frame, text=help_text, justify=tk.LEFT).pack(anchor="w", pady=5)

        def _process_quick_edit():
            self.process_quick_edit_command(command_entry.get().strip(), dialog)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10, anchor="e")
        ttk.Button(btn_frame, text="Appliquer", command=_process_quick_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Annuler", command=dialog.destroy).pack(side=tk.LEFT)

        dialog.bind("<Return>", lambda e: _process_quick_edit())
        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def _parser_instruction(self, instruction):
        """
        Analyse la commande de saisie rapide.
        Retourne un dictionnaire de {cellule: note}.
        Exemples:
        - "B1=12" -> {'B1': 12.0}
        - "B2=13;C2=15.5" -> {'B2': 13.0, 'C2': 15.5}
        - "*1=14;15;16" -> {'B1': 14.0, 'C1': 15.0, 'D1': 16.0}
        """
        import re
        import string

        results = {}
        # Nettoyage : majuscules, suppression des espaces, remplacement des virgules
        command = instruction.upper().replace(' ', '').replace(',', '.')

        # Cas 1 : Ligne complète, ex: *1=14;15;16
        full_line_match = re.match(r"\*(\d+)=([\d.;]+)", command)
        if full_line_match:
            row_num = int(full_line_match.group(1))
            notes_str = full_line_match.group(2)
            notes_list = [float(n) for n in notes_str.split(';') if n]

            # Les colonnes de notes commencent à 'B'
            note_columns = list(string.ascii_uppercase)[1:] # B, C, D...
            for i, note_val in enumerate(notes_list):
                if i < len(note_columns):
                    col_letter = note_columns[i]
                    results[f"{col_letter}{row_num}"] = note_val
            return results

        # Cas 2 & 3 : Affectations unitaires ou multiples, ex: B1=12 ou B2=13;C2=15
        assignments = command.split(';')
        for assignment in assignments:
            if not assignment:
                continue

            single_match = re.match(r"([A-Z])(\d+)=([\d.]+)", assignment)
            if single_match:
                col_letter, row_num_str, note_val_str = single_match.groups()
                cell = f"{col_letter}{row_num_str}"
                results[cell] = float(note_val_str)

        return results

    def process_quick_edit_command(self, command_str, parent_dialog):
        """Traite la commande de l'éditeur rapide en utilisant le nouveau parser."""
        import re

        parsed_results = self._parser_instruction(command_str)

        if not parsed_results:
            messagebox.showerror("Erreur de Syntaxe", "Format de commande non reconnu ou commande vide.", parent=parent_dialog)
            return

        all_items = self.notes_table.get_children()
        notes_to_update = [] # Liste de (eleve_id, type_eval, note_val)

        try:
            for cell, note_val in parsed_results.items():
                match = re.match(r"([A-Z])(\d+)", cell)
                if not match: continue

                col_letter = match.group(1)
                row_num = int(match.group(2))

                if not (0 <= note_val <= 20):
                    raise ValueError(f"Note invalide : {note_val} pour la cellule {cell}. La note doit être entre 0 et 20.")

                if not (0 < row_num <= len(all_items)):
                    raise ValueError(f"La ligne {row_num} est hors des limites (de 1 à {len(all_items)}).")

                eleve_iid = all_items[row_num - 1]
                eleve_id = int(eleve_iid)

                # Convertir la lettre de colonne en index pour les types d'évaluation
                # 'A' est le nom, 'B' est le premier type d'éval (index 0), etc.
                col_index = ord(col_letter) - ord('B')

                if not (0 <= col_index < len(self.evaluation_types_direct)):
                    raise ValueError(f"La colonne '{col_letter}' n'est pas une colonne de note valide.")

                type_evaluation = self.evaluation_types_direct[col_index]
                notes_to_update.append((eleve_id, type_evaluation, note_val))

        except (ValueError, IndexError) as e:
            messagebox.showerror("Erreur de Saisie", f"Erreur : {e}", parent=parent_dialog)
            return

        # --- Application des changements ---
        if not notes_to_update:
            messagebox.showinfo("Information", "Aucune note valide à appliquer.", parent=parent_dialog)
            return

        for eleve_id, type_eval, note in notes_to_update:
            database.add_or_update_note(
                eleve_id, self.selected_notes_enseignement_id,
                self.current_semestre_var.get(), type_eval, note
            )

        messagebox.showinfo("Succès", f"{len(notes_to_update)} note(s) enregistrée(s) avec succès.", parent=parent_dialog)
        parent_dialog.destroy()
        self.load_notes_table()

    def on_professeur_double_click(self, event):
        """Gère le double-clic sur un professeur dans la liste des professeurs."""
        selected_item_iid = self.professeurs_tree.focus()
        if not selected_item_iid:
            return
        prof_id = int(selected_item_iid) # L'iid est l'ID du professeur
        self.show_professeur_details(prof_id)

    def _analyze_student_progress(self, eleve_id):
        """
        Analyse la progression d'un élève dans chaque matière via une régression linéaire.
        Retourne une liste de dictionnaires avec les résultats de l'analyse.
        """
        eleve_details = database.get_eleve_details(eleve_id)
        if not eleve_details or not eleve_details['classe_id']:
            return []

        classe_id = eleve_details['classe_id']
        enseignements = database.get_enseignements_for_classe(classe_id)
        
        analysis_results = []

        # Définir un ordre numérique pour les évaluations pour l'axe du temps
        eval_order = {
            "Interro 1": 1, "Interro 2": 2, "Interro 3": 3,
            "Devoir 1": 4, "Devoir 2": 5
        }
        semestre_order = {"S1": 0, "S2": 1, "S3": 2}
        max_evals_per_semestre = len(eval_order)

        for ens in enseignements:
            ens_id = ens['enseignement_id']
            matiere_nom = ens['nom_matiere']
            
            notes = database.get_all_notes_for_student_subject(eleve_id, ens_id)
            
            if len(notes) < 2:
                analysis_results.append({'matiere': matiere_nom, 'tendance': "Données insuffisantes", 'recommandation': "N/A"})
                continue

            x_time = []
            y_notes = [row['note'] for row in notes]

            for note_row in notes:
                time_point = (semestre_order.get(note_row['semestre'], 99) * max_evals_per_semestre) + eval_order.get(note_row['type_evaluation'], 99)
                x_time.append(time_point)

            try:
                pente, _ = np.polyfit(x_time, y_notes, 1)
            except Exception as e:
                print(f"Erreur de régression pour {matiere_nom}: {e}")
                pente = 0

            if pente > 0.5:
                tendance, recommandation = "Progression positive", "Exercices avancés recommandés."
            elif pente < -0.5:
                tendance, recommandation = "Régression notable", "Séance de rattrapage ou tutorat suggéré."
            else:
                tendance, recommandation = "Progression stable", "Continuer les efforts et la pratique régulière."
            
            analysis_results.append({'matiere': matiere_nom, 'tendance': tendance, 'recommandation': recommandation})

        return analysis_results

if __name__ == "__main__":
    app = AppGestionNotes()
    # Si __init__ a retourné tôt à cause d'un échec de vérification,
    # la fenêtre principale ne sera pas affichée ou sera détruite rapidement.
    # La boucle mainloop ne doit être lancée que si l'initialisation a réussi.
    if hasattr(app, 'main_frame'): # Vérifie si _setup_ui a été appelé (un indicateur)
        app.mainloop()
    else:
        print("L'application n'a pas démarré en raison d'une erreur de vérification ou de licence.")

# Nom de code "Clara" : Clear Logic And Reliable Assistant 
