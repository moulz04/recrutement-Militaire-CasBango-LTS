from flask import Blueprint, render_template, request, redirect, url_for, flash, abort # type: ignore
from flask_login import login_required, current_user # type: ignore
from app.extensions import db
from app.models import Recruiter, Recruit, Zone, Diploma, Speciality # type: ignore
from datetime import datetime

bp = Blueprint('recruteur', __name__, url_prefix='/recruteur')

@bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.get_id().startswith('recruiter_'):
        return redirect(url_for('auth.login'))
    
    search_cni = request.args.get('cni', '').strip()
    clean_cni = ''.join(filter(str.isdigit, search_cni))
    
    zone = Zone.query.get(current_user.id_zone)
    query = Recruit.query.filter_by(id_zone=zone.id)
    
    if clean_cni:
        query = query.filter(Recruit.numero_cni.ilike(f'%{clean_cni}%'))
        recruits = query.order_by(Recruit.date_creation.desc()).all()
    else:
        recruits = query.order_by(Recruit.date_creation.desc()).limit(10).all()
        
    total_count = Recruit.query.filter_by(id_zone=zone.id).count()
    
    return render_template('recruteur/dashboard.html', zone=zone, recruits=recruits, total_count=total_count, search_cni=search_cni)

@bp.route('/register', methods=['GET', 'POST'])
@login_required
def register_recruit():
    if not current_user.get_id().startswith('recruiter_'):
        abort(403)
        
    zone = Zone.query.get(current_user.id_zone)
    diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    specialities = Speciality.query.order_by(Speciality.nom).all()

    if request.method == 'POST':
        import re
        phone = request.form.get('telephone') or ''
        id_card = ''.join(filter(str.isdigit, request.form.get('numero_cni', '')))
        id_specialite = request.form.get('id_specialite', type=int)
        genre = request.form.get('genre')

        # Basic validations
        if not re.match(r'^\d{9}$', phone):
            flash("Format téléphone incorrect. Utilisez 9 chiffres.", "danger")
            return redirect(url_for('recruteur.register_recruit'))
        
        if len(id_card) != 13:
            flash("La CNI doit contenir 13 chiffres.", "danger")
            return redirect(url_for('recruteur.register_recruit'))

        if Recruit.query.filter_by(numero_cni=id_card).first():
            flash("Cette CNI est déjà enregistrée.", "danger")
            return redirect(url_for('recruteur.register_recruit'))

        # Quota checks
        if genre == 'Masculin':
            current_count = Recruit.query.filter_by(id_zone=zone.id, genre='Masculin').count()
            if current_count >= zone.quota_masculin:
                flash(f"Quota Masculin atteint ({zone.quota_masculin}) pour cette zone.", "danger")
                return redirect(url_for('recruteur.register_recruit'))
        elif genre == 'Féminin':
            current_count = Recruit.query.filter_by(id_zone=zone.id, genre='Féminin').count()
            if current_count >= zone.quota_feminin:
                flash(f"Quota Féminin atteint ({zone.quota_feminin}) pour cette zone.", "danger")
                return redirect(url_for('recruteur.register_recruit'))

        new_recruit = Recruit(
            id_zone=zone.id,
            prenom=request.form.get('prenom'),
            nom=(request.form.get('nom') or '').upper(),
            adresse=request.form.get('adresse'),
            date_naissance=datetime.strptime(request.form.get('date_naissance') or '', '%Y-%m-%d'),
            lieu_naissance=request.form.get('lieu_naissance'),
            taille=float(request.form.get('taille') or 0.0),
            groupe_sanguin=request.form.get('groupe_sanguin'),
            telephone=phone,
            numero_cni=id_card,
            id_diplome=int(request.form.get('id_diplome') or 0),
            id_specialite=id_specialite,
            genre=genre
        )
        db.session.add(new_recruit)
        db.session.commit()
        
        try:
            from app.extensions import socketio
            socketio.emit('new_recruit', {
                'id': new_recruit.id,
                'prenom': new_recruit.prenom,
                'nom': new_recruit.nom,
                'cni': new_recruit.numero_cni,
                'age': new_recruit.age,
                'ville': new_recruit.lieu_naissance,
                'statut': new_recruit.statut_medical,
                'diplome': new_recruit.diplome.nom,
                'zone_id': zone.id
            })
        except Exception as e:
            print("SocketIO emit error:", e)

        flash(f"Recrue {new_recruit.prenom} {new_recruit.nom} enregistrée avec succès.", "success")
        return redirect(url_for('recruteur.dashboard'))

    return render_template('recruteur/register.html', diplomas=diplomas, specialities=specialities, zone=zone)

@bp.route('/edit_recruit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_recruit(id):
    if not current_user.get_id().startswith('recruiter_'):
        abort(403)
        
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        flash("Accès refusé : Cette recrue n'appartient pas à votre zone.", "danger")
        return redirect(url_for('recruteur.dashboard'))
        
    diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    specialities = Speciality.query.order_by(Speciality.nom.asc()).all()
    
    if request.method == 'POST':
        import re
        phone = request.form.get('telephone') or ''
        id_card = ''.join(filter(str.isdigit, request.form.get('numero_cni', '')))
        id_specialite = request.form.get('id_specialite', type=int)

        if not re.match(r'^\d{9}$', phone):
            flash("Format téléphone incorrect. Utilisez 9 chiffres.", "danger")
            return redirect(url_for('recruteur.edit_recruit', id=id))
        
        if len(id_card) != 13:
            flash("Numéro de CNI incorrect. Il doit contenir 13 chiffres.", "danger")
            return redirect(url_for('recruteur.edit_recruit', id=id))

        existing_recruit = Recruit.query.filter_by(numero_cni=id_card).first()
        if existing_recruit and existing_recruit.id != id:
            flash(f"Erreur : Le numéro de CNI {id_card} est déjà utilisé par une autre recrue.", "danger")
            return redirect(url_for('recruteur.edit_recruit', id=id))

        recruit.prenom = request.form.get('prenom')
        recruit.nom = (request.form.get('nom') or '').upper()
        recruit.adresse = request.form.get('adresse')
        recruit.date_naissance = datetime.strptime(request.form.get('date_naissance') or '', '%Y-%m-%d')
        recruit.lieu_naissance = request.form.get('lieu_naissance')
        recruit.taille = float(request.form.get('taille') or 0.0)
        recruit.groupe_sanguin = request.form.get('groupe_sanguin')
        recruit.telephone = ''.join(filter(str.isdigit, phone))
        recruit.numero_cni = id_card
        recruit.id_diplome = int(request.form.get('id_diplome') or 0)
        recruit.id_specialite = id_specialite
        recruit.genre = request.form.get('genre')
        
        db.session.commit()
        flash('Recrue modifiée avec succès', 'success')
        return redirect(url_for('recruteur.dashboard'))
        
    return render_template('responsable/edit.html', recruit=recruit, diplomas=diplomas, specialities=specialities)

@bp.route('/recruit/<int:id>')
@login_required
def view_recruit(id):
    if not current_user.get_id().startswith('recruiter_'):
        abort(403)
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        flash("Accès refusé : Cette recrue n'appartient pas à votre zone.", "danger")
        return redirect(url_for('recruteur.dashboard'))
    return render_template('responsable/view.html', recruit=recruit)
