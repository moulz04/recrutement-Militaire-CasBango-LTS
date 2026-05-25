from flask import Blueprint, jsonify, request
from app.extensions import db
from app.models import Manager, Zone, Doctor, SuperAdmin, Recruiter, Psychologist
from flask_login import login_user, logout_user, current_user, login_required

auth_bp = Blueprint('auth_api', __name__)

def _user_info(user, role):
    """Build a consistent user info dict from a user object and role string."""
    info = {
        "id": user.get_id(),
        "role": role,
    }
    if role == 'admin':
        info['nom_utilisateur'] = user.nom_utilisateur
    elif role == 'manager':
        info['nom'] = user.nom
        info['email'] = user.email
    elif role in ('doctor', 'psychologist', 'recruiter'):
        info['nom'] = user.nom
        info['identifiant'] = user.identifiant
        info['id_zone'] = user.id_zone
        zone = Zone.query.get(user.id_zone)
        info['nom_zone'] = zone.nom_zone if zone else None
    elif role == 'responsable':
        info['nom_zone'] = user.nom_zone
        info['nom_responsable'] = user.nom_responsable
        info['grade_responsable'] = user.grade_responsable
        info['telephone_responsable'] = user.telephone_responsable
    return info

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    role = data.get('role')

    user = None
    if role == 'admin':
        user = SuperAdmin.query.filter_by(nom_utilisateur=email).first()
    elif role == 'manager':
        user = Manager.query.filter_by(email=email).first()
    elif role == 'doctor':
        user = Doctor.query.filter_by(identifiant=email).first()
    elif role == 'psychologist':
        user = Psychologist.query.filter_by(identifiant=email).first()
    elif role == 'recruiter':
        user = Recruiter.query.filter_by(identifiant=email).first()
    elif role == 'responsable':
        user = Zone.query.filter_by(identifiant_responsable=email).first()
        if user and not user.est_actif:
            return jsonify({"message": "Compte suspendu : Votre zone est désactivée."}), 403

    if user and user.check_password(password):
        login_user(user)
        return jsonify({
            "message": "Connexion réussie",
            "user": _user_info(user, role)
        })

    return jsonify({"message": "Identifiants invalides"}), 401

@auth_bp.route('/logout', methods=['POST'])
def logout():
    logout_user()
    return jsonify({"message": "Déconnexion réussie"})

@auth_bp.route('/me', methods=['GET'])
def get_me():
    if current_user.is_authenticated:
        uid = current_user.get_id()
        if uid.startswith('admin_'): role = 'admin'
        elif uid.startswith('manager_'): role = 'manager'
        elif uid.startswith('responsable_'): role = 'responsable'
        elif uid.startswith('doctor_'): role = 'doctor'
        elif uid.startswith('psychologist_'): role = 'psychologist'
        elif uid.startswith('recruiter_'): role = 'recruiter'
        else: role = 'unknown'
        return jsonify({
            "authenticated": True,
            "user": _user_info(current_user, role)
        })
    return jsonify({"authenticated": False}), 401

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    name = data.get('name', '')

    if not current_user.is_authenticated:
        # Public admin registration
        if SuperAdmin.query.filter_by(nom_utilisateur=email).first():
            return jsonify({"message": "Cet identifiant admin est déjà utilisé."}), 409
        new_admin = SuperAdmin(nom_utilisateur=email)
        new_admin.set_password(password)
        db.session.add(new_admin)
        db.session.commit()
        return jsonify({"message": "Compte Administrateur créé avec succès."}), 201

    elif current_user.get_id().startswith('admin_'):
        if Manager.query.filter_by(email=email).first():
            return jsonify({"message": "Email déjà utilisé par un manager."}), 409
        new_manager = Manager(nom=name, email=email)
        new_manager.set_password(password)
        db.session.add(new_manager)
        db.session.commit()
        return jsonify({"message": f"Manager {name} créé avec succès."}), 201

    return jsonify({"message": "Accès non autorisé."}), 403
