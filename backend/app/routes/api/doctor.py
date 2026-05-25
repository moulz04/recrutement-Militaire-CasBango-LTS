from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Recruit, Zone, MedicalInfo, Diploma, Speciality
from datetime import datetime, date, timedelta

doctor_api_bp = Blueprint('doctor_api', __name__)

@doctor_api_bp.route('/assessments', methods=['GET'])
@login_required
def medical_assessment_list():
    if not current_user.get_id().startswith('doctor_'):
        return jsonify({"message": "Accès refusé"}), 403

    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    age_min = request.args.get('age_min', type=int)
    age_max = request.args.get('age_max', type=int)
    search_name = request.args.get('search_name', '').strip()
    search_cni = request.args.get('search_cni', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 50

    clean_cni = ''.join(filter(str.isdigit, search_cni))
    zone = Zone.query.get(current_user.id_zone)

    query = Recruit.query.filter_by(id_zone=current_user.id_zone)

    if diploma_ids:
        query = query.filter(Recruit.id_diplome.in_(diploma_ids))
    if speciality_ids:
        query = query.filter(Recruit.id_specialite.in_(speciality_ids))
    if search_cni:
        query = query.filter(Recruit.numero_cni.ilike(f'%{clean_cni}%'))
    if search_name:
        query = query.filter(
            (Recruit.prenom.ilike(f'%{search_name}%')) | 
            (Recruit.nom.ilike(f'%{search_name}%'))
        )
    if age_min or age_max:
        today = date.today()
        if age_min:
            try: max_birth_date = today.replace(year=today.year - age_min)
            except ValueError: max_birth_date = today.replace(year=today.year - age_min, day=28)
            query = query.filter(Recruit.date_naissance <= max_birth_date)
        if age_max:
            try: min_birth_date = today.replace(year=today.year - (age_max + 1)) + timedelta(days=1)
            except ValueError: min_birth_date = today.replace(year=today.year - (age_max + 1), day=28) + timedelta(days=1)
            query = query.filter(Recruit.date_naissance >= min_birth_date)

    pagination = query.order_by(Recruit.date_creation.desc()).paginate(page=page, per_page=per_page)
    recruits_data = []
    for r in pagination.items:
        recruits_data.append({
            "id": r.id,
            "prenom": r.prenom,
            "nom": r.nom,
            "numero_cni": r.numero_cni,
            "age": r.age,
            "genre": r.genre,
            "statut_medical": r.statut_medical,
            "telephone": r.telephone,
            "diplome_nom": r.diplome.nom if r.diplome else '',
            "specialite_nom": r.specialite_rel.nom if r.specialite_rel else ''
        })

    all_diplomas = Diploma.query.all()
    all_diplomas = sorted(all_diplomas, key=lambda d: (d.nom != 'CFEE', d.nom))
    all_specialities = Speciality.query.order_by(Speciality.nom).all()

    return jsonify({
        "recruits": recruits_data,
        "pagination": {
            "page": pagination.page, "pages": pagination.pages,
            "has_prev": pagination.has_prev, "has_next": pagination.has_next,
            "total": pagination.total
        },
        "zone": {"id": zone.id, "nom_zone": zone.nom_zone} if zone else None,
        "all_diplomas": [{"id": d.id, "nom": d.nom} for d in all_diplomas],
        "all_specialities": [{"id": s.id, "nom": s.nom} for s in all_specialities]
    })

@doctor_api_bp.route('/evaluate/<int:id>', methods=['POST'])
@login_required
def evaluate_recruit(id):
    if not current_user.get_id().startswith('doctor_'):
        return jsonify({"message": "Accès refusé"}), 403

    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        return jsonify({"message": "Cette recrue n'appartient pas à votre zone."}), 403

    data = request.get_json()
    statut = data.get('statut')
    date_visite_str = data.get('date_visite')
    motif = data.get('motif')

    if not statut or not date_visite_str:
        return jsonify({"message": "Statut et date de visite requis."}), 400

    recruit.statut_medical = statut
    medical_info = recruit.medical_info
    if not medical_info:
        medical_info = MedicalInfo(id_recrue=recruit.id)
        db.session.add(medical_info)

    medical_info.date_visite = datetime.strptime(date_visite_str, '%Y-%m-%d')
    medical_info.date_decision = date.today()
    medical_info.motif_inaptitude = motif if statut == 'Inapte' else None
    medical_info.nom_medecin = current_user.nom

    db.session.commit()

    try:
        from app.extensions import socketio
        socketio.emit('medical_update', {
            'id': recruit.id,
            'id_zone': recruit.id_zone,
            'statut': recruit.statut_medical
        })
    except Exception:
        pass

    return jsonify({"message": f"Statut médical mis à jour pour {recruit.prenom}."})
