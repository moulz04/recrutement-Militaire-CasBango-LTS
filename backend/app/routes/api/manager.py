from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Manager, Zone, Recruit, Diploma, Speciality

manager_api_bp = Blueprint('manager_api', __name__)

@manager_api_bp.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    if not current_user.get_id().startswith('manager_'):
        return jsonify({"message": "Accès refusé"}), 403

    zones = Zone.query.filter_by(id_manager=current_user.id).all()

    spec_assigned = db.session.query(Speciality.nom, db.func.count(Recruit.id))\
        .join(Recruit, Recruit.id_specialite == Speciality.id)\
        .join(Zone, Recruit.id_zone == Zone.id)\
        .filter(Zone.id_manager == current_user.id)\
        .group_by(Speciality.nom).all()
    specialities_stats = {name: count for name, count in spec_assigned}

    no_spec_count = db.session.query(db.func.count(Recruit.id))\
        .join(Zone, Recruit.id_zone == Zone.id)\
        .filter(Zone.id_manager == current_user.id)\
        .filter(Recruit.id_specialite == None).scalar() or 0
    if no_spec_count > 0:
        specialities_stats["Aucune"] = no_spec_count

    gender_query = db.session.query(Recruit.genre, db.func.count(Recruit.id))\
        .join(Zone).filter(Zone.id_manager == current_user.id)\
        .group_by(Recruit.genre).all()

    aptitude_query = db.session.query(Recruit.statut_medical, db.func.count(Recruit.id))\
        .join(Zone).filter(Zone.id_manager == current_user.id)\
        .group_by(Recruit.statut_medical).all()
    aptitude_stats = {str(s): c for s, c in aptitude_query}
    total_assessed = aptitude_stats.get('Apte', 0) + aptitude_stats.get('Inapte', 0)
    success_rate = (aptitude_stats.get('Apte', 0) / total_assessed * 100) if total_assessed > 0 else 0

    diploma_query = db.session.query(Diploma.nom, db.func.count(Recruit.id))\
        .join(Recruit).join(Zone).filter(Zone.id_manager == current_user.id)\
        .group_by(Diploma.nom).all()

    all_recruits = Recruit.query.join(Zone).filter(Zone.id_manager == current_user.id).all()
    age_bins = {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0}
    for r in all_recruits:
        age = r.age
        if age is not None:
            if age <= 20: age_bins["18-20"] += 1
            elif age <= 25: age_bins["21-25"] += 1
            elif age <= 30: age_bins["26-30"] += 1
            else: age_bins["31+"] += 1

    zones_data = []
    for z in zones:
        count_m = sum(1 for r in z.recrues if r.genre == 'Masculin')
        count_f = sum(1 for r in z.recrues if r.genre == 'Féminin')
        count_total = len(z.recrues)
        quota_total = (z.quota_masculin or 500) + (z.quota_feminin or 100)
        percentage = round(count_total / quota_total * 100) if quota_total > 0 else 0
        zones_data.append({
            "id": z.id, "nom_zone": z.nom_zone, "nom_responsable": z.nom_responsable,
            "grade_responsable": z.grade_responsable, "est_actif": z.est_actif,
            "quota_masculin": z.quota_masculin, "quota_feminin": z.quota_feminin,
            "quota_total": quota_total, "recrues_count": count_total,
            "count_m": count_m, "count_f": count_f, "percentage": percentage
        })

    return jsonify({
        "stats": {
            "total_recruits": len(all_recruits), "total_zones": len(zones),
            "specialities": specialities_stats, "genders": {g: c for g, c in gender_query},
            "diplomas": {d: c for d, c in diploma_query}, "aptitude": aptitude_stats,
            "ages": age_bins, "success_rate": float(f"{success_rate:.1f}")
        },
        "zones": zones_data
    })

@manager_api_bp.route('/zones', methods=['GET'])
@login_required
def list_zones():
    if not current_user.get_id().startswith('manager_'):
        return jsonify({"message": "Accès refusé"}), 403
    zones = Zone.query.filter_by(id_manager=current_user.id).all()
    zones_data = []
    for z in zones:
        count_m = sum(1 for r in z.recrues if r.genre == 'Masculin')
        count_f = sum(1 for r in z.recrues if r.genre == 'Féminin')
        count_total = len(z.recrues)
        quota_total = (z.quota_masculin or 500) + (z.quota_feminin or 100)
        percentage = round(count_total / quota_total * 100) if quota_total > 0 else 0
        zones_data.append({
            "id": z.id, "nom_zone": z.nom_zone, "nom_responsable": z.nom_responsable,
            "telephone_responsable": z.telephone_responsable, "est_actif": z.est_actif,
            "quota_masculin": z.quota_masculin, "quota_feminin": z.quota_feminin,
            "quota_total": quota_total, "recrues_count": count_total,
            "count_m": count_m, "count_f": count_f, "percentage": percentage
        })
    return jsonify({"zones": zones_data})

@manager_api_bp.route('/toggle_zone/<int:id>', methods=['GET'])
@login_required
def toggle_zone(id):
    if not current_user.get_id().startswith('manager_'):
        return jsonify({"message": "Accès refusé"}), 403
    zone = Zone.query.get_or_404(id)
    zone.est_actif = not zone.est_actif
    db.session.commit()
    status = "activée" if zone.est_actif else "désactivée"
    return jsonify({"message": f"Zone {zone.nom_zone} {status}.", "est_actif": zone.est_actif})

@manager_api_bp.route('/options', methods=['GET', 'POST'])
@login_required
def manage_options():
    if not current_user.get_id().startswith('manager_'):
        return jsonify({"message": "Accès refusé"}), 403

    if request.method == 'POST':
        data = request.get_json()
        action = data.get('action')
        if action == 'add_diploma':
            name = data.get('nom_diplome')
            if name:
                try:
                    db.session.add(Diploma(nom=name))
                    db.session.commit()
                    return jsonify({"message": f'Diplôme "{name}" ajouté.'})
                except Exception:
                    db.session.rollback()
                    return jsonify({"message": "Ce diplôme existe déjà."}), 409
        elif action == 'add_speciality':
            name = data.get('nom_specialite')
            if name:
                try:
                    db.session.add(Speciality(nom=name))
                    db.session.commit()
                    return jsonify({"message": f'Spécialité "{name}" ajoutée.'})
                except Exception:
                    db.session.rollback()
                    return jsonify({"message": "Cette spécialité existe déjà."}), 409
        elif action == 'delete_diploma':
            d = Diploma.query.get(data.get('id'))
            if d:
                if d.recrues:
                    return jsonify({"message": "Impossible, des recrues y sont rattachées."}), 400
                db.session.delete(d)
                db.session.commit()
                return jsonify({"message": "Diplôme supprimé."})
        elif action == 'delete_speciality':
            s = Speciality.query.get(data.get('id'))
            if s:
                if s.recrues:
                    return jsonify({"message": "Impossible, des recrues y sont rattachées."}), 400
                db.session.delete(s)
                db.session.commit()
                return jsonify({"message": "Spécialité supprimée."})
        return jsonify({"message": "Action inconnue"}), 400

    diplomas = Diploma.query.all()
    specialities = Speciality.query.all()
    return jsonify({
        "diplomas": [{"id": d.id, "nom": d.nom} for d in diplomas],
        "specialities": [{"id": s.id, "nom": s.nom} for s in specialities]
    })
