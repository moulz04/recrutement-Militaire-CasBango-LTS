from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app.models import Recruit, Zone

recruteur_api_bp = Blueprint('recruteur_api', __name__)

@recruteur_api_bp.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    if not current_user.get_id().startswith('recruiter_'):
        return jsonify({"message": "Accès refusé"}), 403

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

    recruits_data = []
    for r in recruits:
        recruits_data.append({
            "id": r.id,
            "prenom": r.prenom,
            "nom": r.nom,
            "numero_cni": r.numero_cni,
            "age": r.age,
            "genre": r.genre,
            "statut_medical": r.statut_medical,
            "note_psychotechnique": r.note_psychotechnique,
            "telephone": r.telephone,
            "diplome_nom": r.diplome.nom if r.diplome else '',
            "specialite_nom": r.specialite_rel.nom if r.specialite_rel else ''
        })

    return jsonify({
        "zone": {"id": zone.id, "nom_zone": zone.nom_zone} if zone else None,
        "recruits": recruits_data,
        "total_count": total_count,
        "search_cni": search_cni
    })
