from flask import Blueprint, render_template, redirect, url_for, flash, request # type: ignore
from app.extensions import db
from app.models import Manager, Zone, Doctor, SuperAdmin, Recruiter, Psychologist # type: ignore
from flask_login import login_user, logout_user, login_required, current_user # type: ignore

bp = Blueprint('auth', __name__)

@bp.route('/')
def index():
    return redirect(url_for('auth.login'))

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')

        if role == 'admin':
            user = SuperAdmin.query.filter_by(nom_utilisateur=email).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('admin.user_management'))
        elif role == 'manager':
            user = Manager.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('manager.dashboard'))
        elif role == 'psychologue':
            from app.models import Psychologist # type: ignore
            user = Psychologist.query.filter_by(identifiant=email).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('psychologue.dashboard'))
        elif role == 'doctor':
            doctor = Doctor.query.filter_by(identifiant=email).first()
            if doctor and doctor.check_password(password):
                login_user(doctor)
                return redirect(url_for('doctor.medical_assessment_list'))
        elif role == 'recruteur':
            user = Recruiter.query.filter_by(identifiant=email).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('recruteur.dashboard'))
        else: # Responsable login
            zone = Zone.query.filter_by(identifiant_responsable=email).first()
            if zone and zone.check_password(password):
                if not zone.est_actif:
                    flash('Compte suspendu : Cette zone de recrutement est actuellement désactivée.', 'danger')
                    return redirect(url_for('auth.login'))
                login_user(zone)
                return redirect(url_for('responsable.list_recruits'))
        
        flash('Identifiants invalides', 'danger')
    
    admin_exists = SuperAdmin.query.first() is not None
    return render_template('auth/login.html', admin_exists=admin_exists)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    # On vérifie s'il existe déjà au moins un admin (pour l'affichage informatif uniquement)
    admin_exists = SuperAdmin.query.first() is not None

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'admin') # Par défaut admin pour l'inscription publique
        
        # Si l'utilisateur n'est pas connecté, il s'inscrit en tant qu'ADMIN
        if not current_user.is_authenticated:
            if SuperAdmin.query.filter_by(nom_utilisateur=email).first():
                flash('Cet identifiant admin est déjà utilisé.', 'danger')
                return redirect(url_for('auth.register'))
                
            new_admin = SuperAdmin(nom_utilisateur=email)
            new_admin.set_password(password)
            db.session.add(new_admin)
            db.session.commit()
            flash('Compte Administrateur créé avec succès. Vous pouvez maintenant vous connecter.', 'success')
            return redirect(url_for('auth.login'))
        
        # Si un ADMIN est connecté, il peut inscrire d'autres types d'utilisateurs (Managers)
        elif current_user.get_id().startswith('admin_'):
            if Manager.query.filter_by(email=email).first():
                flash('Email déjà utilisé par un manager.', 'danger')
                return redirect(url_for('auth.register'))
            
            new_manager = Manager(nom=name, email=email)
            new_manager.set_password(password)
            db.session.add(new_manager)
            db.session.commit()
            flash(f'Manager {name} créé avec succès.', 'success')
            return redirect(url_for('admin.user_management'))
        
        else:
            flash('Accès non autorisé.', 'danger')
            return redirect(url_for('auth.login'))
            
    return render_template('auth/register.html', admin_exists=admin_exists)

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
