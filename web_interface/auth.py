import sys
import os
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user

# Ajout du chemin parent pour accéder au module database
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

import database # Importe depuis c:\Users\User\NoteFlow\database.py

auth_bp = Blueprint('auth', __name__)
login_manager = LoginManager()

class User(UserMixin):
    def __init__(self, id, nom_complet):
        self.id = id
        self.nom_complet = nom_complet

@login_manager.user_loader
def load_user(user_id):
    # Flask-Login attend que cette fonction retourne un objet utilisateur, ou None
    # Nous devons récupérer les infos du professeur depuis la base de données
    # en utilisant user_id (qui est l'ID du professeur)
    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom_complet FROM professeurs WHERE id = ?", (user_id,))
    prof_data = cursor.fetchone()
    conn.close()
    if prof_data:
        return User(id=prof_data['id'], nom_complet=prof_data['nom_complet'])
    return None

@login_manager.unauthorized_handler
def unauthorized():
    flash("Vous devez être connecté pour accéder à cette page.", "warning")
    return redirect(url_for('auth.login'))

@auth_bp.route('/login', methods=['GET'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('login.html')

@auth_bp.route('/login', methods=['POST'])
def login_post():
    nom_complet = request.form.get('nom_complet')
    password = request.form.get('password')

    prof_id = database.verify_professeur_password(nom_complet, password)

    if prof_id:
        user = User(id=prof_id, nom_complet=nom_complet)
        login_user(user) # Gère la session
        flash(f'Connexion réussie. Bienvenue {nom_complet}!', 'success')
        return redirect(url_for('main.dashboard'))
    else:
        flash('Identifiants incorrects. Veuillez réessayer.', 'danger')
        return redirect(url_for('auth.login'))

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Vous avez été déconnecté.', 'info')
    return redirect(url_for('auth.login'))