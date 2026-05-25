from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Recruit, Zone, Diploma, Speciality
from datetime import datetime, date, timedelta
from sqlalchemy import or_

responsable_api_bp = Blueprint('responsable_api', __name__)

def _recruit_to_dict(r):
    return {
        "id": r.id, "prenom": r.prenom, "nom": r.nom,
        "numero_cni": r.numero_cni, "age": r.age,
        "lieu_naissance": r.lieu_naissance, "genre": r.genre,
        "telephone": r.telephone, "adresse": r.adresse,
        "taille": r.taille, "groupe_sanguin": r.groupe_sanguin,
        "date_naissance": r.date_naissance.strftime('%Y-%m-%d') if r.date_naissance else '',
        "statut_medical": r.statut_medical,
        "note_psychotechnique": r.note_psychotechnique,
        "est_verte": r.est_verte,
        "id_zone": r.id_zone,
        "id_diplome": r.id_diplome,
        "id_specialite": r.id_specialite,
        "diplome_nom": r.diplome.nom if r.diplome else '',
        "specialite_nom": r.specialite_rel.nom if r.specialite_rel else '',
        "date_creation": r.date_creation.strftime('%d/%m/%Y %H:%M') if r.date_creation else '',
        "psycho_note": f"{r.psychotechnical_test.note}/{r.psychotechnical_test.max_note}" if r.psychotechnical_test else None,
        "medical_info": {
            "date_visite": r.medical_info.date_visite.strftime('%d/%m/%Y') if r.medical_info and r.medical_info.date_visite else '',
            "nom_medecin": r.medical_info.nom_medecin if r.medical_info else '',
            "motif_inaptitude": r.medical_info.motif_inaptitude if r.medical_info else ''
        } if r.medical_info else None
    }

def _apply_filters(query, args):
    status_filter = args.get('status')
    diploma_ids = args.getlist('diploma_ids', type=int)
    speciality_ids = args.getlist('speciality_ids', type=int)
    search_query = args.get('search', '').strip()
    genre_filter = args.get('genre')
    min_age = args.get('min_age', type=int)
    max_age = args.get('max_age', type=int)
    min_grade = args.get('min_grade', type=int)
    max_grade = args.get('max_grade', type=int)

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
        today = date.today()
        if min_age:
            try: max_birth_date = today.replace(year=today.year - min_age)
            except ValueError: max_birth_date = today.replace(year=today.year - min_age, day=28)
            query = query.filter(Recruit.date_naissance <= max_birth_date)
        if max_age:
            try: min_birth_date = today.replace(year=today.year - (max_age + 1)) + timedelta(days=1)
            except ValueError: min_birth_date = today.replace(year=today.year - (max_age + 1), day=28) + timedelta(days=1)
            query = query.filter(Recruit.date_naissance >= min_birth_date)
    return query

@responsable_api_bp.route('/list', methods=['GET'])
@login_required
def list_recruits():
    zone_id = request.args.get('zone', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = 50

    zone = None
    managed_zones = []
    query = Recruit.query

    uid = current_user.get_id()
    if uid.startswith('responsable_'):
        zone = Zone.query.get(current_user.id)
        query = query.filter_by(id_zone=current_user.id)
    elif uid.startswith('manager_'):
        managed_zones = Zone.query.filter_by(id_manager=current_user.id).all()
        if zone_id:
            zone = Zone.query.get(zone_id)
            if zone and zone.id_manager == current_user.id:
                query = query.filter_by(id_zone=zone_id)
            else:
                zone = None
        else:
            zone_ids = [z.id for z in managed_zones]
            query = query.filter(Recruit.id_zone.in_(zone_ids))
    elif zone_id:
        zone = Zone.query.get(zone_id)
        query = query.filter_by(id_zone=zone_id)

    query = _apply_filters(query, request.args)

    total_count = query.count()

    # Stats
    aptitude_data = db.session.query(Recruit.statut_medical, db.func.count(Recruit.id))\
        .filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Recruit.statut_medical).all()
    aptitude_stats = {str(s): c for s, c in aptitude_data}

    gender_data = db.session.query(Recruit.genre, db.func.count(Recruit.id))\
        .filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Recruit.genre).all()
    gender_stats = {s: c for s, c in gender_data}

    diploma_data = db.session.query(Diploma.nom, db.func.count(Recruit.id))\
        .join(Recruit).filter(Recruit.id.in_(query.with_entities(Recruit.id))).group_by(Diploma.nom).all()
    diploma_stats = {n: c for n, c in diploma_data}

    current_recruit_ids = query.with_entities(Recruit.id)
    spec_results = db.session.query(Speciality.nom, db.func.count(Recruit.id))\
        .join(Recruit, Recruit.id_specialite == Speciality.id)\
        .filter(Recruit.id.in_(current_recruit_ids)).group_by(Speciality.nom).all()
    spec_stats = {n: c for n, c in spec_results}
    no_spec = db.session.query(db.func.count(Recruit.id))\
        .filter(Recruit.id.in_(current_recruit_ids), Recruit.id_specialite == None).scalar() or 0
    if no_spec > 0:
        spec_stats["Aucune"] = no_spec

    all_for_age = query.all()
    age_bins = {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0}
    for r in all_for_age:
        age = r.age
        if age is not None:
            if age <= 20: age_bins["18-20"] += 1
            elif age <= 25: age_bins["21-25"] += 1
            elif age <= 30: age_bins["26-30"] += 1
            else: age_bins["31+"] += 1

    apt_count = aptitude_stats.get('Apte', 0)
    inapt_count = aptitude_stats.get('Inapte', 0)
    green_count = query.filter(Recruit.est_verte == True).count()

    eligible_count = 0
    if uid.startswith('responsable_'):
        eligible_count = query.filter(
            or_(Recruit.statut_medical == 'Apte', Recruit.note_psychotechnique != None),
            Recruit.est_verte == False
        ).count()

    pagination = query.order_by(Recruit.date_creation.desc()).paginate(page=page, per_page=per_page)
    recruits = [_recruit_to_dict(r) for r in pagination.items]

    all_diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
    all_specialities = Speciality.query.order_by(Speciality.nom).all()

    return jsonify({
        "recruits": recruits,
        "pagination": {
            "page": pagination.page, "pages": pagination.pages,
            "has_prev": pagination.has_prev, "has_next": pagination.has_next,
            "prev_num": pagination.prev_num, "next_num": pagination.next_num,
            "total": pagination.total
        },
        "zone": {"id": zone.id, "nom_zone": zone.nom_zone, "quota_masculin": zone.quota_masculin,
                  "quota_feminin": zone.quota_feminin} if zone else None,
        "managed_zones": [{"id": z.id, "nom_zone": z.nom_zone} for z in managed_zones],
        "total_count": total_count, "apt_count": apt_count, "inapt_count": inapt_count,
        "green_count": green_count, "eligible_count": eligible_count,
        "all_diplomas": [{"id": d.id, "nom": d.nom} for d in all_diplomas],
        "all_specialities": [{"id": s.id, "nom": s.nom} for s in all_specialities],
        "stats": {"aptitude": aptitude_stats, "genders": gender_stats,
                  "diplomas": diploma_stats, "specialities": spec_stats, "ages": age_bins}
    })

@responsable_api_bp.route('/mark_results_green', methods=['POST'])
@login_required
def mark_results_green():
    if not current_user.get_id().startswith('responsable_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    recruit_ids = data.get('recruit_ids', [])
    if recruit_ids:
        count = Recruit.query.filter(Recruit.id.in_(recruit_ids), Recruit.id_zone == current_user.id)\
            .update({Recruit.est_verte: True}, synchronize_session=False)
        db.session.commit()
    else:
        count = 0
    return jsonify({"message": f"{count} recrues marquées comme 'Recrue Verte'.", "count": count})

@responsable_api_bp.route('/green', methods=['GET'])
@login_required
def green_recruits():
    genre_filter = request.args.get('genre')
    zone_id = request.args.get('id_zone', type=int)
    query = Recruit.query
    zone = None
    managed_zones = []
    uid = current_user.get_id()

    if uid.startswith('responsable_'):
        zone = Zone.query.get(current_user.id)
        query = query.filter_by(id_zone=current_user.id)
    elif uid.startswith('manager_'):
        managed_zones = Zone.query.filter_by(id_manager=current_user.id).all()
        if zone_id:
            query = query.filter_by(id_zone=zone_id)
            zone = Zone.query.get(zone_id)
        else:
            query = query.filter(Recruit.id_zone.in_([z.id for z in managed_zones]))
    else:
        return jsonify({"message": "Accès refusé"}), 403

    query = query.filter_by(est_verte=True)
    if genre_filter:
        query = query.filter_by(genre=genre_filter)

    recruits = query.order_by(Recruit.date_creation.desc()).all()
    return jsonify({
        "recruits": [_recruit_to_dict(r) for r in recruits],
        "zone": {"id": zone.id, "nom_zone": zone.nom_zone} if zone else None,
        "managed_zones": [{"id": z.id, "nom_zone": z.nom_zone} for z in managed_zones]
    })

@responsable_api_bp.route('/register', methods=['GET', 'POST'])
@login_required
def register_recruit():
    uid = current_user.get_id()
    if not (uid.startswith('responsable_') or uid.startswith('recruiter_')):
        return jsonify({"message": "Accès refusé"}), 403

    if uid.startswith('responsable_'):
        zone = Zone.query.get(current_user.id)
        if not current_user.est_actif:
            return jsonify({"message": "Zone désactivée."}), 403
    else:
        zone = Zone.query.get(current_user.id_zone)

    if request.method == 'GET':
        diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
        specialities = Speciality.query.order_by(Speciality.nom.asc()).all()
        male_count = Recruit.query.filter_by(id_zone=zone.id, genre='Masculin').count()
        female_count = Recruit.query.filter_by(id_zone=zone.id, genre='Féminin').count()
        return jsonify({
            "diplomas": [{"id": d.id, "nom": d.nom} for d in diplomas],
            "specialities": [{"id": s.id, "nom": s.nom} for s in specialities],
            "zone": {"id": zone.id, "nom_zone": zone.nom_zone,
                      "quota_masculin": zone.quota_masculin, "quota_feminin": zone.quota_feminin},
            "male_count": male_count, "female_count": female_count
        })

    data = request.get_json()
    import re
    phone = data.get('telephone', '')
    id_card = ''.join(filter(str.isdigit, data.get('numero_cni', '')))

    if not re.match(r'^\d{9}$', phone):
        return jsonify({"message": "Format téléphone incorrect (9 chiffres)."}), 400
    if len(id_card) != 13:
        return jsonify({"message": "CNI doit contenir 13 chiffres."}), 400
    if Recruit.query.filter_by(numero_cni=id_card).first():
        return jsonify({"message": f"CNI {id_card} déjà enregistré."}), 409

    genre = data.get('genre')
    if genre == 'Masculin':
        if Recruit.query.filter_by(id_zone=zone.id, genre='Masculin').count() >= zone.quota_masculin:
            return jsonify({"message": f"Quota Masculin atteint ({zone.quota_masculin})."}), 400
    elif genre == 'Féminin':
        if Recruit.query.filter_by(id_zone=zone.id, genre='Féminin').count() >= zone.quota_feminin:
            return jsonify({"message": f"Quota Féminin atteint ({zone.quota_feminin})."}), 400

    new_recruit = Recruit(
        id_zone=zone.id, prenom=data.get('prenom'), nom=(data.get('nom') or '').upper(),
        adresse=data.get('adresse'),
        date_naissance=datetime.strptime(data.get('date_naissance', ''), '%Y-%m-%d'),
        lieu_naissance=data.get('lieu_naissance'), taille=float(data.get('taille', 0)),
        groupe_sanguin=data.get('groupe_sanguin'), telephone=phone, numero_cni=id_card,
        id_diplome=int(data.get('id_diplome', 0)),
        id_specialite=data.get('id_specialite') if data.get('id_specialite') else None,
        genre=genre
    )
    db.session.add(new_recruit)
    db.session.commit()

    try:
        from app.extensions import socketio
        socketio.emit('new_recruit', {
            'id': new_recruit.id, 'id_zone': zone.id,
            'prenom': new_recruit.prenom, 'nom': new_recruit.nom
        })
    except Exception:
        pass

    return jsonify({"message": f"Recrue {new_recruit.prenom} {new_recruit.nom} enregistrée.", "id": new_recruit.id}), 201

@responsable_api_bp.route('/view/<int:id>', methods=['GET'])
@login_required
def view_recruit(id):
    recruit = Recruit.query.get_or_404(id)
    return jsonify({"recruit": _recruit_to_dict(recruit)})

@responsable_api_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_recruit(id):
    recruit = Recruit.query.get_or_404(id)

    if request.method == 'GET':
        diplomas = Diploma.query.order_by(Diploma.nom.asc()).all()
        specialities = Speciality.query.order_by(Speciality.nom.asc()).all()
        return jsonify({
            "recruit": _recruit_to_dict(recruit),
            "diplomas": [{"id": d.id, "nom": d.nom} for d in diplomas],
            "specialities": [{"id": s.id, "nom": s.nom} for s in specialities]
        })

    data = request.get_json()
    import re
    phone = data.get('telephone', '')
    id_card = ''.join(filter(str.isdigit, data.get('numero_cni', '')))

    if not re.match(r'^\d{9}$', phone):
        return jsonify({"message": "Format téléphone incorrect."}), 400
    if len(id_card) != 13:
        return jsonify({"message": "CNI doit contenir 13 chiffres."}), 400

    existing = Recruit.query.filter_by(numero_cni=id_card).first()
    if existing and existing.id != id:
        return jsonify({"message": f"CNI {id_card} déjà utilisé."}), 409

    recruit.prenom = data.get('prenom')
    recruit.nom = (data.get('nom') or '').upper()
    recruit.adresse = data.get('adresse')
    recruit.date_naissance = datetime.strptime(data.get('date_naissance', ''), '%Y-%m-%d')
    recruit.lieu_naissance = data.get('lieu_naissance')
    recruit.taille = float(data.get('taille', 0))
    recruit.groupe_sanguin = data.get('groupe_sanguin')
    recruit.telephone = ''.join(filter(str.isdigit, phone))
    recruit.numero_cni = id_card
    recruit.id_diplome = int(data.get('id_diplome', 0))
    recruit.id_specialite = data.get('id_specialite') if data.get('id_specialite') else None
    recruit.genre = data.get('genre')

    db.session.commit()
    return jsonify({"message": "Recrue modifiée avec succès."})

@responsable_api_bp.route('/view_staff', methods=['GET'])
@login_required
def view_staff():
    if not current_user.get_id().startswith('responsable_'):
        return jsonify({"message": "Accès refusé"}), 403
    from app.models import Doctor, Psychologist, Recruiter
    doctors = Doctor.query.filter_by(id_zone=current_user.id).all()
    psychologists = Psychologist.query.filter_by(id_zone=current_user.id).all()
    recruiters = Recruiter.query.filter_by(id_zone=current_user.id).all()
    return jsonify({
        "doctors": [{"id": d.id, "nom": d.nom, "identifiant": d.identifiant, "telephone": d.telephone} for d in doctors],
        "psychologists": [{"id": p.id, "nom": p.nom, "identifiant": p.identifiant, "telephone": p.telephone} for p in psychologists],
        "recruiters": [{"id": r.id, "nom": r.nom, "identifiant": r.identifiant, "telephone": r.telephone} for r in recruiters]
    })
