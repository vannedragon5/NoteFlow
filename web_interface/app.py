import sys
import os
from flask import Flask, render_template, redirect, url_for, request, jsonify
from flask_login import login_required, current_user # type: ignore

# Ajout du chemin parent pour accéder au module database et auth
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir) # Pour database.py
sys.path.append(current_dir) # Pour auth.py (si auth.py est dans le même dossier que app.py)

from auth import auth_bp, login_manager # Importe depuis web_interface/auth.py
import database # Importe depuis c:\Users\User\NoteFlow\database.py

# Pour mDNS (Zeroconf)
from zeroconf import ServiceInfo, Zeroconf # type: ignore
import socket
import signal
import atexit

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24) # Clé secrète pour les sessions, TRÈS IMPORTANT

# Initialisation de Flask-Login
login_manager.init_app(app)
login_manager.login_view = 'auth.login' # Redirige vers cette vue si @login_required échoue

# Enregistrement des Blueprints
app.register_blueprint(auth_bp, url_prefix='/auth')

# Création d'un blueprint "main" pour les routes principales de l'application
from flask import Blueprint
main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))

@main_bp.route('/dashboard')
@login_required # Protège cette route
def dashboard():
    # Récupérer les enseignements (classes et matières) pour le professeur connecté
    # current_user.id est l'ID du professeur stocké par Flask-Login
    enseignements = database.get_enseignements_for_professeur(current_user.id)
    return render_template('dashboard.html', enseignements=enseignements)

@main_bp.route('/enseignement/<int:enseignement_id>/notes')
@login_required
def gerer_notes_enseignement(enseignement_id):
    enseignement = database.get_enseignement_details(enseignement_id)
    if not enseignement:
        return "Enseignement non trouvé", 404

    # Vérifier si le professeur connecté a le droit de voir cet enseignement
    # (logique d'autorisation à affiner si nécessaire)
    prof_enseignements = database.get_enseignements_for_professeur(current_user.id)
    if enseignement_id not in [ens['enseignement_id'] for ens in prof_enseignements]:
        return "Accès non autorisé à cet enseignement.", 403

    eleves = database.get_eleves_by_classe_id(enseignement['classe_id'])
    
    # Types d'évaluation fixes pour l'affichage (comme dans NoteFlow.py)
    evaluation_types = ["Interro 1", "Interro 2", "Interro 3", "Devoir 1", "Devoir 2"]

    # Les notes seront chargées par JavaScript pour le semestre sélectionné.
    # On passe les élèves et les détails de l'enseignement au template.
    return render_template('notes_enseignement.html', 
                           enseignement=enseignement, 
                           eleves=eleves,
                           evaluation_types=evaluation_types)

@main_bp.route('/api/enseignement/<int:enseignement_id>/semestre/<string:semestre>/notes', methods=['GET'])
@login_required
def get_notes_api(enseignement_id, semestre):
    # TODO: Vérifier l'autorisation du professeur pour cet enseignement_id
    notes = database.get_notes_for_display(enseignement_id, semestre) # {eleve_id: {type_eval: {note: N, coeff: C}}}
    return jsonify(notes)

@main_bp.route('/api/enseignement/<int:enseignement_id>/semestre/<string:semestre>/notes', methods=['POST'])
@login_required
def save_notes_api(enseignement_id, semestre):
    # TODO: Vérifier l'autorisation du professeur pour cet enseignement_id
    data = request.get_json() # { eleve_id: { type_evaluation: note_value_str, ... }, ... }
    
    if not data:
        return jsonify({"status": "error", "message": "Aucune donnée reçue"}), 400

    all_success = True
    error_messages = []

    for eleve_id_str, notes_eleve in data.items():
        try:
            eleve_id = int(eleve_id_str)
            for type_eval, note_str in notes_eleve.items():
                if note_str is None or note_str.strip() == "": # Note vide, on la supprime
                    success_del, msg_del = database.delete_specific_note(eleve_id, enseignement_id, semestre, type_eval)
                    if not success_del:
                        all_success = False
                        error_messages.append(f"Erreur suppression note {type_eval} élève {eleve_id}: {msg_del}")
                else:
                    note_val = float(note_str)
                    # Le coefficient de la note individuelle est géré par défaut (1.0) dans add_or_update_note
                    # si non spécifié. Pour l'instant, on ne le gère pas depuis l'interface web.
                    success_add, msg_add = database.add_or_update_note(
                        eleve_id, enseignement_id, semestre, type_eval, note_val
                    )
                    if not success_add:
                        all_success = False
                        error_messages.append(f"Erreur sauvegarde note {type_eval} élève {eleve_id}: {msg_add}")
        except ValueError:
            all_success = False
            error_messages.append(f"Note invalide pour élève {eleve_id_str}.")
        except Exception as e:
            all_success = False
            error_messages.append(f"Erreur inattendue pour élève {eleve_id_str}: {str(e)}")
            
    if all_success:
        return jsonify({"status": "success", "message": "Notes enregistrées avec succès."})
    else:
        return jsonify({"status": "error", "message": "Certaines notes n'ont pas pu être enregistrées.", "errors": error_messages}), 500

app.register_blueprint(main_bp)

zeroconf_instance = None
service_info = None

def get_local_ip():
    """Tente de récupérer l'adresse IP locale de la machine."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # N'a pas besoin d'être joignable
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def register_mdns_service(port=5000):
    global zeroconf_instance, service_info
    try:
        local_ip = get_local_ip()
        hostname = socket.gethostname()
        service_name = f"NoteFlow Web Service._http._tcp.local."
        server_name = f"{hostname.split('.')[0]}.local." # ex: MONPC.local.

        service_info = ServiceInfo(
            "_http._tcp.local.",
            service_name,
            addresses=[socket.inet_aton(local_ip)],
            port=port,
            properties={'path': '/'}, # Propriété optionnelle
            server=server_name,
        )
        zeroconf_instance = Zeroconf()
        zeroconf_instance.register_service(service_info)
        print(f"Service mDNS '{service_name}' enregistré sur {server_name} ({local_ip}:{port})")
    except Exception as e:
        print(f"Erreur lors de l'enregistrement du service mDNS: {e}")

def unregister_mdns_service():
    global zeroconf_instance, service_info
    if zeroconf_instance and service_info:
        print("Désenregistrement du service mDNS...")
        zeroconf_instance.unregister_service(service_info)
        zeroconf_instance.close()
        print("Service mDNS désenregistré.")


if __name__ == '__main__':
    # Assurez-vous que les tables de la base de données sont créées
    database.create_tables()
    
    app_port = 5000 # Définir le port ici

    # Enregistrer le service mDNS
    register_mdns_service(port=app_port)

    # S'assurer que le service mDNS est désenregistré à la sortie
    atexit.register(unregister_mdns_service)
    # Gérer SIGINT (Ctrl+C) et SIGTERM pour un arrêt propre
    signal.signal(signal.SIGINT, lambda signum, frame: unregister_mdns_service() or sys.exit(0))
    signal.signal(signal.SIGTERM, lambda signum, frame: unregister_mdns_service() or sys.exit(0))

    print(f"Serveur web démarré. Accessible sur http://{get_local_ip()}:{app_port} ou http://{socket.gethostname().split('.')[0]}.local:{app_port}")
    print("Pour un accès externe (non recommandé ici), assurez-vous que le port est ouvert et redirigé.")
    
    from waitress import serve
    try:
        serve(app, host='0.0.0.0', port=app_port)
    finally:
        # Cette partie pourrait ne pas être atteinte si SIGTERM est géré par le parent (NoteFlow.py)
        # mais atexit devrait couvrir la plupart des cas de sortie normale.
        unregister_mdns_service()
        