from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Recruit, Zone, PsychotechnicalTest, Diploma, Speciality
from datetime import datetime, date, timedelta, timezone

psychologue_api_bp = Blueprint('psychologue_api', __name__)

@psychologue_api_bp.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    if not current_user.get_id().startswith('psychologist_'):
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
            "note_psychotechnique": r.note_psychotechnique,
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

@psychologue_api_bp.route('/evaluate/<int:id>', methods=['POST'])
@login_required
def evaluate_recruit(id):
    if not current_user.get_id().startswith('psychologist_'):
        return jsonify({"message": "Accès refusé"}), 403

    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        return jsonify({"message": "Cette recrue n'appartient pas à votre zone."}), 403

    data = request.get_json()
    note = data.get('note')
    commentaire = data.get('commentaire')
    max_note = 20

    if note is None or not isinstance(note, (int, float)) or note < 0 or note > max_note:
        return jsonify({"message": f"La note doit être comprise entre 0 et {max_note}."}), 400

    test = recruit.psychotechnical_test
    if not test:
        test = PsychotechnicalTest(id_recrue=recruit.id)
        db.session.add(test)

    test.note = float(note)
    test.max_note = max_note
    test.commentaire = commentaire
    test.nom_psychologue = current_user.nom
    test.date_test = datetime.now(timezone.utc).replace(tzinfo=None)

    recruit.note_psychotechnique = float(note)
    db.session.commit()

    try:
        from app.extensions import socketio
        socketio.emit('psycho_update', {
            'id': recruit.id,
            'id_zone': recruit.id_zone,
            'note': recruit.note_psychotechnique
        })
    except Exception:
        pass

    return jsonify({"message": f"Test psychotechnique enregistré pour {recruit.prenom} {recruit.nom}."})
