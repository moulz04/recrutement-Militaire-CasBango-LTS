from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, json, abort  # type: ignore
from flask_login import login_required, current_user  # type: ignore
from app.extensions import db
from app.models import Recruit, Zone, Diploma, Speciality
from datetime import datetime

bp = Blueprint('responsable', __name__, url_prefix='/responsable')

@bp.route('/recruits')
@login_required
def list_recruits():
    zone_id = request.args.get('zone', type=int)
    status_filter = request.args.get('status')
    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    search_query = request.args.get('search', '').strip()
    genre_filter = request.args.get('genre')
    min_age = request.args.get('min_age', type=int)
    max_age = request.args.get('max_age', type=int)
    min_grade = request.args.get('min_grade', type=int)
    max_grade = request.args.get('max_grade', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = 50

    zone = None
    managed_zones = []
    query = Recruit.query
    
    if current_user.get_id().startswith('responsable_'):
        zone = Zone.query.get(current_user.id)
        query = query.filter_by(id_zone=current_user.id)
    elif current_user.get_id().startswith('manager_'):
        managed_zones = Zone.query.filter_by(id_manager=current_user.id).all()
        if zone_id:
            zone = Zone.query.get(zone_id)
            if zone and zone.id_manager == current_user.id:
                query = query.filter_by(id_zone=zone_id)
            else:
                zone = None # Security/Sanity check
        else:
            # Manager global view: filter by all zones managed by this manager
            zone_ids = [z.id for z in managed_zones]
            query = query.filter(Recruit.id_zone.in_(zone_ids))
    elif zone_id:
        zone = Zone.query.get(zone_id)
        query = query.filter_by(id_zone=zone_id)
        
    if status_filter:
        query = query.filter_by(statut_medical=status_filter)
    
    if diploma_ids:
        query = query.filter(Recruit.id_diplome.in_(diploma_ids))
        
    if speciality_ids:
        query = query.filter(Recruit.id_specialite.in_(speciality_ids))
    
    if genre_filter:
        query = query.filter_by(genre=genre_filter)
    
    if min_grade is not None:
        query = query.filter(Recruit.note_psychotechnique >= min_grade)
    if max_grade is not None:
        query = query.filter(Recruit.note_psychotechnique <= max_grade)
    
    if search_query:
        query = query.filter(
            (Recruit.prenom.ilike(f'%{search_query}%')) | 
            (Recruit.nom.ilike(f'%{search_query}%')) |
            (Recruit.numero_cni.ilike(f'%{search_query}%')) |
            (Recruit.telephone.ilike(f'%{search_query}%'))
        )
    
    if min_age or max_age:
        from datetime import date, timedelta
        today = date.today()
        if min_age:
            # Safer year subtraction for Feb 29
            try:
                max_birth_date = today.replace(year=today.year - min_age)
            except ValueError:
                max_birth_date = today.replace(year=today.year - min_age, day=28)
            query = query.filter(Recruit.date_naissance <= max_birth_date)
        if max_age:
            try:
                min_birth_date = today.replace(year=today.year - (max_age + 1)) + timedelta(days=1)
            except ValueError:
                min_birth_date = today.replace(year=today.year - (max_age + 1), day=28) + timedelta(days=1)
            query = query.filter(Recruit.date_naissance >= min_birth_date)
    
    # Base stats (overall for the current selection/zone)
    total_count = query.count()
    
    # Detailed stats for charts
    aptitude_data = db.session.query(Recruit.statut_medical, db.func.count(Recruit.id))\
        .filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Recruit.statut_medical).all()
    aptitude_stats: dict[str, int] = {str(status): count for status, count in aptitude_data}
    
    gender_data = db.session.query(Recruit.genre, db.func.count(Recruit.id))\
        .filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Recruit.genre).all()
    gender_stats = {sex: count for sex, count in gender_data}
    
    diploma_data = db.session.query(Diploma.nom, db.func.count(Recruit.id))\
        .join(Recruit).filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Diploma.nom).all()
    diploma_stats = {name: count for name, count in diploma_data}

    def get_speciality_stats(query_base):
        # Join with Speciality but must be careful to handle NULLs separately as "Aucune"
        # Since we use query_base as a starting filter, we get IDs first
        current_recruit_ids = query_base.with_entities(Recruit.id)
        
        # Count by specialty name
        results = db.session.query(Speciality.nom, db.func.count(Recruit.id))\
            .join(Recruit, Recruit.id_specialite == Speciality.id)\
            .filter(Recruit.id.in_(current_recruit_ids))\
            .group_by(Speciality.nom).all()
        
        stats_dict = {name: count for name, count in results}
        
        # Count "Aucune" (where id_specialite is NULL)
        no_spec_count = db.session.query(db.func.count(Recruit.id))\
            .filter(Recruit.id.in_(current_recruit_ids))\
            .filter(Recruit.id_specialite == None).scalar() or 0
        
        if no_spec_count > 0:
            stats_dict["Aucune"] = no_spec_count
            
        return stats_dict

    spec_stats = get_speciality_stats(query)

    # Age stats
    all_recruits_for_stats = query.all()
    age_bins = {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0}
    for r in all_recruits_for_stats:
        age = r.age
        if age is not None:
            if age <= 20: age_bins["18-20"] += 1
            elif age <= 25: age_bins["21-25"] += 1
            elif age <= 30: age_bins["26-30"] += 1
            else: age_bins["31+"] += 1
    age_stats = age_bins

    # Summary counts for cards
    apt_count = aptitude_stats.get('Apte', 0)
    inapt_count = aptitude_stats.get('Inapte', 0)
    green_count = query.filter(Recruit.est_verte == True).count()
    
    # Fetch data for filter dropdowns
    # Fetch and sort diplomas alphabetically
    all_diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    all_specialities = Speciality.query.order_by(Speciality.nom).all()

    # Pagination
    pagination = query.order_by(Recruit.date_creation.desc()).paginate(page=page, per_page=per_page)
    recruits = pagination.items
    
    # Check if there are any recruits eligible for Green Status in the current query
    # Criteria: Must be (Apte OR have a Note) AND not already be marked as Green
    eligible_count = 0
    if current_user.get_id().startswith('responsable_'):
        from sqlalchemy import or_
        eligible_count = query.filter(
            or_(Recruit.statut_medical == 'Apte', Recruit.note_psychotechnique != None),
            Recruit.est_verte == False
        ).count()

    return render_template('responsable/list.html', 
                         recruits=recruits, 
                         pagination=pagination,
                         zone=zone, 
                         managed_zones=managed_zones,
                         total_count=total_count,
                         eligible_count=eligible_count,
                         apt_count=apt_count,
                         inapt_count=inapt_count,
                         green_count=green_count,
                         current_status=status_filter,
                         diploma_ids=diploma_ids,
                         speciality_ids=speciality_ids,
                         current_genre=genre_filter,
                         min_grade=min_grade,
                         max_grade=max_grade,
                         min_age=min_age,
                         max_age=max_age,
                         all_diplomas=all_diplomas,
                         all_specialities=all_specialities,
                         search=search_query,
                         stats={
                             'aptitude': aptitude_stats,
                             'genders': gender_stats,
                             'diplomas': diploma_stats,
                             'specialities': spec_stats,
                             'ages': age_stats
                         })

@bp.route('/mark_results_green', methods=['POST'])
@login_required
def mark_results_green():
    if not current_user.get_id().startswith('responsable_'):
        abort(403)
        
    # Extraction des filtres pour le fallback et la redirection
    status_filter = request.args.get('status')
    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    search_query = request.args.get('search', '').strip()
    genre_filter = request.args.get('genre')
    min_age = request.args.get('min_age', type=int)
    max_age = request.args.get('max_age', type=int)
    min_grade = request.args.get('min_grade', type=int)
    max_grade = request.args.get('max_grade', type=int)

    # Get IDs from checkboxes
    recruit_ids = request.form.getlist('recruit_ids', type=int)
    
    if recruit_ids:
        # Mark only selected recruits
        count = Recruit.query.filter(Recruit.id.in_(recruit_ids), Recruit.id_zone == current_user.id).update({Recruit.est_verte: True}, synchronize_session=False)
        db.session.commit()
    else:
        # Fallback to current filtering logic if no specific IDs sent (compatible with old behavior if button clicked without check)
        query = Recruit.query.filter_by(id_zone=current_user.id)
        
        if status_filter:
            query = query.filter_by(statut_medical=status_filter)
        if diploma_ids:
            query = query.filter(Recruit.id_diplome.in_(diploma_ids))
        if speciality_ids:
            query = query.filter(Recruit.id_specialite.in_(speciality_ids))
        if genre_filter:
            query = query.filter_by(genre=genre_filter)
        if search_query:
            search = f"%{search_query}%"
            query = query.filter(Recruit.nom.ilike(search) | Recruit.prenom.ilike(search) | Recruit.numero_cni.ilike(search) | Recruit.telephone.ilike(search))
            
        if min_age:
            from datetime import date
            max_birth_date = date.today().replace(year=date.today().year - min_age)
            query = query.filter(Recruit.date_naissance <= max_birth_date)
        if max_age:
            from datetime import date
            min_birth_date = date.today().replace(year=date.today().year - (max_age + 1))
            query = query.filter(Recruit.date_naissance > min_birth_date)
    
        if min_grade is not None:
            query = query.filter(Recruit.note_psychotechnique >= min_grade)
        if max_grade is not None:
            query = query.filter(Recruit.note_psychotechnique <= max_grade)
    
        # Final check: Must be Apte OR have a Note
        from sqlalchemy import or_
        query = query.filter(or_(Recruit.statut_medical == 'Apte', Recruit.note_psychotechnique != None))
        count = query.update({Recruit.est_verte: True}, synchronize_session=False)
        db.session.commit()
    
    flash(f"{count} recrues ont été marquées comme 'Recrue Verte'.", "success")
    return redirect(url_for('responsable.list_recruits', status=status_filter, search=search_query, min_age=min_age, max_age=max_age))

@bp.route('/green_recruits')
@login_required
def green_recruits():
    genre_filter = request.args.get('genre')
    zone_id = request.args.get('id_zone', type=int)
    # Only for responsables or managers
    query = Recruit.query
    zone = None
    managed_zones = []
    
    if current_user.get_id().startswith('responsable_'):
        zone = Zone.query.get(current_user.id)
        query = query.filter_by(id_zone=current_user.id)
    elif current_user.get_id().startswith('manager_'):
        managed_zones = Zone.query.filter_by(id_manager=current_user.id).all()
        if zone_id:
            query = query.filter_by(id_zone=zone_id)
            zone = Zone.query.get(zone_id)
        else:
            query = query.filter(Recruit.id_zone.in_([z.id for z in managed_zones]))
    else:
        abort(403)

    # Filter for "Green" recruits that have been manually marked
    query = query.filter_by(est_verte=True)
    
    if genre_filter:
        query = query.filter_by(genre=genre_filter)
    
    recruits = query.order_by(Recruit.date_creation.desc()).all()
    
    return render_template('responsable/green_recruits.html', 
                         recruits=recruits, 
                         zone=zone,
                         managed_zones=managed_zones,
                         current_genre=genre_filter)

@bp.route('/register_recruit', methods=['GET', 'POST'])
@login_required
def register_recruit():
    zone = Zone.query.get(current_user.id)
    if not current_user.est_actif:
        flash("Accès refusé : Votre zone est actuellement désactivée. Veuillez contacter un administrateur.", "danger")
        return redirect(url_for('responsable.list_recruits'))
        
    diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    if request.method == 'POST':
        import re
        phone = request.form.get('telephone') or ''
        id_card = ''.join(filter(str.isdigit, request.form.get('numero_cni', '')))
        id_specialite = request.form.get('id_specialite', type=int)

        if not re.match(r'^\d{9}$', phone):
            flash("Format téléphone incorrect. Utilisez 9 chiffres (ex: 777777777)", "danger")
            return redirect(url_for('responsable.register_recruit'))
        
        if len(id_card) != 13:
            flash("Numéro de CNI incorrect. Il doit contenir exactement 13 chiffres.", "danger")
            return redirect(url_for('responsable.register_recruit'))

        if Recruit.query.filter_by(numero_cni=id_card).first():
            flash(f"Erreur : Le numéro de CNI {id_card} est déjà enregistré dans le système.", "danger")
            return redirect(url_for('responsable.register_recruit'))



        genre = request.form.get('genre')

        # Quota check by gender
        if genre == 'Masculin':
            current_count = Recruit.query.filter_by(id_zone=zone.id, genre='Masculin').count()
            if current_count >= zone.quota_masculin:
                flash(f"Quota Masculin atteint ({zone.quota_masculin}). Impossible d'ajouter plus de recrues masculines pour cette zone.", "danger")
                return redirect(url_for('responsable.register_recruit'))
        elif genre == 'Féminin':
            current_count = Recruit.query.filter_by(id_zone=zone.id, genre='Féminin').count()
            if current_count >= zone.quota_feminin:
                flash(f"Quota Féminin atteint ({zone.quota_feminin}). Impossible d'ajouter plus de recrues féminines pour cette zone.", "danger")
                return redirect(url_for('responsable.register_recruit'))


        clean_phone = ''.join(filter(str.isdigit, phone))
        new_recruit = Recruit(
            id_zone=zone.id,
            prenom=request.form.get('prenom'),
            nom=(request.form.get('nom') or '').upper(),
            adresse=request.form.get('adresse'),
            date_naissance=datetime.strptime(request.form.get('date_naissance') or '', '%Y-%m-%d'),
            lieu_naissance=request.form.get('lieu_naissance'),
            taille=float(request.form.get('taille') or 0.0),
            groupe_sanguin=request.form.get('groupe_sanguin'),
            telephone=clean_phone,
            numero_cni=id_card,
            id_diplome=int(request.form.get('id_diplome') or 0),
            id_specialite=id_specialite,
            genre=request.form.get('genre')
        )
        db.session.add(new_recruit)
        db.session.commit()
        
        try:
            from app.extensions import socketio
            socketio.emit('new_recruit', {
                'id': new_recruit.id,
                'id_zone': zone.id,
                'prenom': new_recruit.prenom,
                'nom': new_recruit.nom,
                'genre': new_recruit.genre,
                'cni': new_recruit.numero_cni
            })
        except Exception as e:
            print("SocketIO Error:", e)
            
        flash('Recrue enregistrée avec succès', 'success')
        return redirect(url_for('responsable.list_recruits'))
    from app.models import Speciality
    specialities = Speciality.query.order_by(Speciality.nom.asc()).all()
    male_count = Recruit.query.filter_by(id_zone=zone.id, genre='Masculin').count()
    female_count = Recruit.query.filter_by(id_zone=zone.id, genre='Féminin').count()
    
    return render_template('responsable/register.html', 
                         diplomas=diplomas, 
                         specialities=specialities,
                         zone=zone,
                         male_count=male_count,
                         female_count=female_count)

@bp.route('/staff')
@login_required
def view_staff():
    if not current_user.get_id().startswith('responsable_'):
        abort(403)
    from ..models import Doctor, Psychologist, Recruiter  # type: ignore
    doctors = Doctor.query.filter_by(id_zone=current_user.id).all()
    psychologists = Psychologist.query.filter_by(id_zone=current_user.id).all()
    recruiters = Recruiter.query.filter_by(id_zone=current_user.id).all()
    return render_template('responsable/view_staff.html', doctors=doctors, psychologists=psychologists, recruiters=recruiters)

@bp.route('/recruit/<int:id>')
def view_recruit(id):
    recruit = Recruit.query.get_or_404(id)
    return render_template('responsable/view.html', recruit=recruit)

@bp.route('/edit_recruit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_recruit(id):
    if not current_user.is_active:
        flash("Accès refusé : Votre zone est actuellement désactivée.", "danger")
        return redirect(url_for('responsable.list_recruits'))
        
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id:
        flash("Accès refusé : Cette recrue n'appartient pas à votre zone.", "danger")
        return redirect(url_for('responsable.list_recruits'))
        
    diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    if request.method == 'POST':
        import re
        phone = request.form.get('telephone') or ''
        id_card = ''.join(filter(str.isdigit, request.form.get('numero_cni', '')))
        id_specialite = request.form.get('id_specialite', type=int)

        if not re.match(r'^\d{9}$', phone):
            flash("Format téléphone incorrect. Utilisez 9 chiffres (ex: 777777777)", "danger")
            return redirect(url_for('responsable.edit_recruit', id=id))
        
        if len(id_card) != 13:
            flash("Numéro de CNI incorrect. Il doit contenir exactement 13 chiffres.", "danger")
            return redirect(url_for('responsable.edit_recruit', id=id))

        existing_recruit = Recruit.query.filter_by(numero_cni=id_card).first()
        if existing_recruit and existing_recruit.id != id:
            flash(f"Erreur : Le numéro de CNI {id_card} est déjà utilisé par une autre recrue.", "danger")
            return redirect(url_for('responsable.edit_recruit', id=id))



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
        return redirect(url_for('responsable.list_recruits'))
        
    from app.models import Speciality
    specialities = Speciality.query.order_by(Speciality.nom.asc()).all()
    return render_template('responsable/edit.html', recruit=recruit, diplomas=diplomas, specialities=specialities)
