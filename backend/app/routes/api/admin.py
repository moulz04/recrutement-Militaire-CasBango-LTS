from flask import Blueprint, jsonify, request, abort, send_file
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Manager, Zone, Doctor, SuperAdmin, Psychologist, Recruiter, Recruit, Diploma

admin_api_bp = Blueprint('admin_api', __name__)

@admin_api_bp.route('/users', methods=['GET'])
@login_required
def get_users():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403

    managers = Manager.query.all()
    zones = Zone.query.all()
    doctors = Doctor.query.all()
    psychologists = Psychologist.query.all()
    recruiters = Recruiter.query.all()
    admins = SuperAdmin.query.all()

    return jsonify({
        "managers": [{"id": m.id, "nom": m.nom, "email": m.email} for m in managers],
        "zones": [{
            "id": z.id, "nom_zone": z.nom_zone, "nom_responsable": z.nom_responsable,
            "grade_responsable": z.grade_responsable, "identifiant_responsable": z.identifiant_responsable,
            "telephone_responsable": z.telephone_responsable, "id_manager": z.id_manager,
            "quota_masculin": z.quota_masculin, "quota_feminin": z.quota_feminin,
            "est_actif": z.est_actif,
            "manager_nom": next((m.nom for m in managers if m.id == z.id_manager), ''),
            "doctors": [{"id": d.id, "nom": d.nom, "identifiant": d.identifiant, "telephone": d.telephone} for d in doctors if d.id_zone == z.id],
            "psychologists": [{"id": p.id, "nom": p.nom, "identifiant": p.identifiant, "telephone": p.telephone} for p in psychologists if p.id_zone == z.id],
            "recruiters": [{"id": r.id, "nom": r.nom, "identifiant": r.identifiant, "telephone": r.telephone} for r in recruiters if r.id_zone == z.id],
        } for z in zones],
        "doctors": [{"id": d.id, "nom": d.nom, "identifiant": d.identifiant, "telephone": d.telephone, "id_zone": d.id_zone,
                      "nom_zone": next((z.nom_zone for z in zones if z.id == d.id_zone), None)} for d in doctors],
        "psychologists": [{"id": p.id, "nom": p.nom, "identifiant": p.identifiant, "telephone": p.telephone, "id_zone": p.id_zone,
                            "nom_zone": next((z.nom_zone for z in zones if z.id == p.id_zone), None)} for p in psychologists],
        "recruiters": [{"id": r.id, "nom": r.nom, "identifiant": r.identifiant, "telephone": r.telephone, "id_zone": r.id_zone,
                         "nom_zone": next((z.nom_zone for z in zones if z.id == r.id_zone), None)} for r in recruiters],
        "admins": [{"id": a.id, "nom_utilisateur": a.nom_utilisateur} for a in admins],
    })

@admin_api_bp.route('/add_manager', methods=['POST'])
@login_required
def add_manager():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    if Manager.query.filter_by(email=data.get('email')).first():
        return jsonify({"message": "Email déjà utilisé."}), 409
    m = Manager(nom=data['nom'], email=data['email'])
    m.set_password(data['mot_de_passe'])
    db.session.add(m)
    db.session.commit()
    return jsonify({"message": f"Manager {data['nom']} créé."}), 201

@admin_api_bp.route('/add_zone', methods=['POST'])
@login_required
def add_zone():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    if Zone.query.filter_by(identifiant_responsable=data.get('identifiant_responsable')).first():
        return jsonify({"message": "Identifiant déjà utilisé."}), 409
    if Zone.query.filter_by(telephone_responsable=data.get('telephone_responsable')).first():
        return jsonify({"message": "Téléphone déjà utilisé."}), 409
    z = Zone(nom_zone=data['nom_zone'], nom_responsable=data['nom_responsable'],
             identifiant_responsable=data['identifiant_responsable'],
             grade_responsable=data.get('grade_responsable', ''),
             telephone_responsable=data.get('telephone_responsable', ''),
             id_manager=int(data['manager_id']),
             quota_masculin=int(data.get('quota_masculin', 500)),
             quota_feminin=int(data.get('quota_feminin', 100)))
    z.set_password(data['mot_de_passe'])
    db.session.add(z)
    db.session.commit()
    try:
        from app.extensions import socketio
        socketio.emit('new_zone', {'manager_id': z.id_manager, 'nom_zone': z.nom_zone})
    except Exception:
        pass
    return jsonify({"message": f"Zone {data['nom_zone']} créée."}), 201

@admin_api_bp.route('/add_doctor', methods=['POST'])
@login_required
def add_doctor():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    if Doctor.query.filter_by(identifiant=data.get('identifiant')).first():
        return jsonify({"message": "Matricule déjà utilisé."}), 409
    d = Doctor(nom=data['nom'], identifiant=data['identifiant'], telephone=data.get('telephone', ''), id_zone=int(data['id_zone']))
    d.set_password(data['mot_de_passe'])
    db.session.add(d)
    db.session.commit()
    return jsonify({"message": f"Médecin {data['nom']} ajouté."}), 201

@admin_api_bp.route('/add_psychologist', methods=['POST'])
@login_required
def add_psychologist():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    if Psychologist.query.filter_by(identifiant=data.get('identifiant')).first():
        return jsonify({"message": "Identifiant déjà utilisé."}), 409
    p = Psychologist(nom=data['nom'], identifiant=data['identifiant'], telephone=data.get('telephone', ''), id_zone=int(data['id_zone']))
    p.set_password(data['mot_de_passe'])
    db.session.add(p)
    db.session.commit()
    return jsonify({"message": f"Chef Testeur {data['nom']} ajouté."}), 201

@admin_api_bp.route('/add_recruiter', methods=['POST'])
@login_required
def add_recruiter():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    if Recruiter.query.filter_by(identifiant=data.get('identifiant')).first():
        return jsonify({"message": "Identifiant déjà utilisé."}), 409
    r = Recruiter(nom=data['nom'], identifiant=data['identifiant'], telephone=data.get('telephone', ''), id_zone=int(data['id_zone']))
    r.set_password(data['mot_de_passe'])
    db.session.add(r)
    db.session.commit()
    return jsonify({"message": f"Recruteur {data['nom']} ajouté."}), 201

@admin_api_bp.route('/update_user', methods=['POST'])
@login_required
def update_user():
    if not current_user.get_id().startswith('admin_'):
        return jsonify({"message": "Accès refusé"}), 403
    data = request.get_json()
    user_type = data.get('user_type')
    user_id = data.get('user_id')
    new_username = data.get('nom_utilisateur')
    new_password = data.get('mot_de_passe')

    user = None
    if user_type == 'manager':
        user = Manager.query.get(user_id)
        if new_username: user.email = new_username
        if data.get('nom'): user.nom = data['nom']
    elif user_type == 'admin':
        user = SuperAdmin.query.get(user_id)
        if new_username: user.nom_utilisateur = new_username
    elif user_type == 'responsable':
        user = Zone.query.get(user_id)
        if new_username: user.identifiant_responsable = new_username
        if data.get('nom'): user.nom_zone = data['nom']
        if data.get('nom_responsable'): user.nom_responsable = data['nom_responsable']
        if data.get('grade_responsable'): user.grade_responsable = data['grade_responsable']
        if data.get('telephone_responsable'): user.telephone_responsable = data['telephone_responsable']
        if data.get('manager_id'): user.id_manager = data['manager_id']
        if data.get('quota_masculin') is not None: user.quota_masculin = data['quota_masculin']
        if data.get('quota_feminin') is not None: user.quota_feminin = data['quota_feminin']
    elif user_type == 'doctor':
        user = Doctor.query.get(user_id)
        if new_username: user.identifiant = new_username
        if data.get('nom'): user.nom = data['nom']
        if data.get('id_zone'): user.id_zone = data['id_zone']
        if data.get('telephone'): user.telephone = data['telephone']
    elif user_type == 'psychologist':
        user = Psychologist.query.get(user_id)
        if new_username: user.identifiant = new_username
        if data.get('nom'): user.nom = data['nom']
        if data.get('id_zone'): user.id_zone = data['id_zone']
        if data.get('telephone'): user.telephone = data['telephone']
    elif user_type == 'recruiter':
        user = Recruiter.query.get(user_id)
        if new_username: user.identifiant = new_username
        if data.get('nom'): user.nom = data['nom']
        if data.get('id_zone'): user.id_zone = data['id_zone']
        if data.get('telephone'): user.telephone = data['telephone']
    else:
        return jsonify({"message": "Type inconnu"}), 400

    if user and new_password:
        user.set_password(new_password)
    db.session.commit()
    return jsonify({"message": "Profil mis à jour."})


import io
import os
from datetime import datetime
import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm

def _parse_int_list(arg_name):
    val = request.args.get(arg_name, '')
    if not val:
        return []
    if ',' in val:
        return [int(x) for x in val.split(',') if x.strip().isdigit()]
    if val.strip().isdigit():
        return [int(val)]
    vals = request.args.getlist(arg_name)
    result = []
    for v in vals:
        if isinstance(v, str) and ',' in v:
            result.extend([int(x) for x in v.split(',') if x.strip().isdigit()])
        elif str(v).strip().isdigit():
            result.append(int(v))
    return result

@admin_api_bp.route('/export/excel', methods=['GET'])
@admin_api_bp.route('/export_excel', methods=['GET'])
@login_required
def export_excel():
    zone_id = request.args.get('zone', type=int)
    status = request.args.get('status')
    diploma_ids = _parse_int_list('diploma_ids')
    speciality_ids = _parse_int_list('speciality_ids')
    min_age = request.args.get('min_age', type=int)
    max_age = request.args.get('max_age', type=int)
    min_grade = request.args.get('min_grade', type=int)
    max_grade = request.args.get('max_grade', type=int)
    genre = request.args.get('genre')
    est_verte = request.args.get('est_verte', type=int)

    user_id_str = current_user.get_id()
    query = Recruit.query

    if user_id_str.startswith('manager_'):
        manager_id = int(user_id_str.split('_')[1])
        if zone_id:
            zone = Zone.query.get_or_404(zone_id)
            if zone.id_manager != manager_id:
                abort(403)
            query = query.filter_by(id_zone=zone_id)
            zone_name = zone.nom_zone
        else:
            query = query.join(Zone).filter(Zone.id_manager == manager_id)
            zone_name = "TOUTES_MES_ZONES"
    elif user_id_str.startswith('responsable_'):
        responsable_id = int(user_id_str.split('_')[1])
        if zone_id and zone_id != responsable_id:
            abort(403)
        query = query.filter_by(id_zone=responsable_id)
        zone = Zone.query.get(responsable_id)
        zone_name = zone.nom_zone if zone else "ZONE"
    else:
        if zone_id:
            zone = Zone.query.get_or_404(zone_id)
            query = query.filter_by(id_zone=zone_id)
            zone_name = zone.nom_zone
        else:
            zone_name = "global"

    if status:
        query = query.filter_by(statut_medical=status)
        status_name = f"liste {status}"
    else:
        status_name = "liste complete"

    if diploma_ids:
        diplomas = Diploma.query.filter(Diploma.id.in_(diploma_ids)).all()
        if diplomas:
            query = query.filter(Recruit.id_diplome.in_(diploma_ids))
            diploma_names = "-".join([d.nom for d in diplomas])
            status_name += f"_{diploma_names}"

    if est_verte:
        query = query.filter_by(est_verte=True)
        status_name += "_VERT"

    if genre:
        query = query.filter_by(genre=genre)
        genre_label = "HOMME" if "Mascul" in genre else "FEMME"
        status_name += f"_{genre_label}"

    if speciality_ids:
        from app.models import Speciality
        specialities = Speciality.query.filter(Speciality.id.in_(speciality_ids)).all()
        if specialities:
            query = query.filter(Recruit.id_specialite.in_(speciality_ids))
            spec_names = "-".join([s.nom for s in specialities])
            status_name += f"_{spec_names}"

    if min_age or max_age:
        from datetime import date, timedelta
        today = date.today()
        if min_age:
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
        status_name += f" ages {min_age or ''}-{max_age or ''}"

    if min_grade is not None:
        query = query.filter(Recruit.note_psychotechnique >= min_grade)
        status_name += f" Gmin_{min_grade}"
    if max_grade is not None:
        query = query.filter(Recruit.note_psychotechnique <= max_grade)
        status_name += f" Gmax_{max_grade}"

    recruits = query.order_by(Recruit.nom.asc()).all()
    zn_slug = zone_name.replace(' ', '_').upper()
    filename = f"ZONE_{zn_slug}_{status_name.replace(' ', '_').upper()}".replace('__', '_') + ".xlsx"

    data = []
    for r in recruits:
        row = {
            'Prénom': r.prenom,
            'Nom': r.nom,
            'Sexe': r.genre,
            'Zone': r.zone.nom_zone,
            'CNI': r.numero_cni,
            'Téléphone': r.telephone,
            'Date Naissance': r.date_naissance.strftime('%d/%m/%Y') if r.date_naissance else '',
            'Lieu Naissance': r.lieu_naissance,
            'Adresse': r.adresse,
            'Taille (m)': r.taille,
            'Groupe Sanguin': r.groupe_sanguin,
            'Diplôme': r.diplome.nom,
            'Spécialité': r.specialite_rel.nom if r.specialite_rel else '',
            'Statut Médical': r.statut_medical,
            'Note Psyco': f"{r.psychotechnical_test.note}/{r.psychotechnical_test.max_note}" if r.psychotechnical_test else '',
            'Recrue Verte': 'Oui' if r.est_verte else 'Non',
            'Date Inscription': r.date_creation.strftime('%d/%m/%Y %H:%M')
        }
        if r.medical_info:
            row['Date Visite'] = r.medical_info.date_visite.strftime('%d/%m/%Y') if r.medical_info.date_visite else ''
            row['Médecin'] = r.medical_info.nom_medecin or ''
            row['Motif Inaptitude'] = r.medical_info.motif_inaptitude or ''
        else:
            row['Date Visite'] = ''
            row['Médecin'] = ''
            row['Motif Inaptitude'] = ''
        data.append(row)

    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Recrues')
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True)

@admin_api_bp.route('/export/pdf', methods=['GET'])
@admin_api_bp.route('/export_pdf', methods=['GET'])
@login_required
def export_pdf():
    zone_id = request.args.get('zone', type=int)
    status = request.args.get('status')
    diploma_ids = _parse_int_list('diploma_ids')
    speciality_ids = _parse_int_list('speciality_ids')
    min_age = request.args.get('min_age', type=int)
    max_age = request.args.get('max_age', type=int)
    min_grade = request.args.get('min_grade', type=int)
    max_grade = request.args.get('max_grade', type=int)
    genre = request.args.get('genre')
    est_verte = request.args.get('est_verte', type=int)

    user_id_str = current_user.get_id()
    query = Recruit.query

    if user_id_str.startswith('manager_'):
        manager_id = int(user_id_str.split('_')[1])
        if zone_id:
            zone = Zone.query.get_or_404(zone_id)
            if zone.id_manager != manager_id:
                abort(403)
            query = query.filter_by(id_zone=zone_id)
            zone_name = zone.nom_zone
            title = f"Liste des Recrues - Zone : {zone.nom_zone}"
        else:
            query = query.join(Zone).filter(Zone.id_manager == manager_id)
            zone_name = "TOUTES_MES_ZONES"
            title = "Liste des Recrues - Toutes mes Zones"
    elif user_id_str.startswith('responsable_'):
        responsable_id = int(user_id_str.split('_')[1])
        if zone_id and zone_id != responsable_id:
            abort(403)
        query = query.filter_by(id_zone=responsable_id)
        zone = Zone.query.get(responsable_id)
        zone_name = zone.nom_zone if zone else "ZONE"
        title = f"Liste des Recrues - Zone : {zone_name}"
    else:
        if zone_id:
            zone = Zone.query.get_or_404(zone_id)
            query = query.filter_by(id_zone=zone_id)
            zone_name = zone.nom_zone
            title = f"Liste des Recrues - Zone : {zone.nom_zone}"
        else:
            zone_name = "global"
            title = "Liste Globale des Recrues"

    status_name = "liste"
    if status:
        query = query.filter_by(statut_medical=status)
        subtitle = f"Filtré par statut : {status}"
        status_name += f"_{status}"
    else:
        subtitle = "Toutes les recrues"

    if est_verte:
        query = query.filter_by(est_verte=True)
        title = "RAPPORT ÉLITE : RECRUES VERTES"
        status_name += "_VERTE"

    genre_label = ""
    if genre:
        query = query.filter_by(genre=genre)
        genre_label = "HOMME" if "Mascul" in genre else "FEMME"
        subtitle += f" | Genre : {genre_label}"
        status_name += f"_{genre_label}"

    if diploma_ids:
        diplomas = Diploma.query.filter(Diploma.id.in_(diploma_ids)).all()
        if diplomas:
            query = query.filter(Recruit.id_diplome.in_(diploma_ids))
            diploma_names = "-".join([d.nom for d in diplomas])
            title += f" - {diploma_names}"
            status_name += f"_{diploma_names}"

    if speciality_ids:
        from app.models import Speciality
        specialities = Speciality.query.filter(Speciality.id.in_(speciality_ids)).all()
        if specialities:
            query = query.filter(Recruit.id_specialite.in_(speciality_ids))
            spec_names = "-".join([s.nom for s in specialities])
            title += f" - Spécialités: {spec_names}"
            status_name += f"_{spec_names}"

    if min_age or max_age:
        from datetime import date, timedelta
        today = date.today()
        if min_age:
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
        status_name += f" ages {min_age or ''}-{max_age or ''}"
        title += f" (Âges: {min_age or ''}-{max_age or ''})"

    if min_grade is not None:
        query = query.filter(Recruit.note_psychotechnique >= min_grade)
        status_name += f" Gmin_{min_grade}"
        title += f" (Min Psycho: {min_grade})"
    if max_grade is not None:
        query = query.filter(Recruit.note_psychotechnique <= max_grade)
        status_name += f" Gmax_{max_grade}"
        title += f" (Max Psycho: {max_grade})"

    zn_slug = zone_name.replace(' ', '_').upper()
    filename = f"ZONE_{zn_slug}_{status_name.replace(' ', '_').upper()}".replace('__', '_') + ".pdf"

    recruits = query.all()

    stats = {
        'zones': {},
        'sex': {'Masculin': 0, 'Féminin': 0},
        'ages': {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0},
        'diplomas': {},
        'specialties': {}
    }

    for r in recruits:
        zn = r.zone.nom_zone
        stats['zones'][zn] = stats['zones'].get(zn, 0) + 1
        genre_label = r.genre
        stats['sex'][genre_label] = stats['sex'].get(genre_label, 0) + 1
        age = r.age
        if age:
            if age <= 20: stats['ages']["18-20"] += 1
            elif age <= 25: stats['ages']["21-25"] += 1
            elif age <= 30: stats['ages']["26-30"] += 1
            else: stats['ages']["31+"] += 1
        dn = r.diplome.nom
        stats['diplomas'][dn] = stats['diplomas'].get(dn, 0) + 1
        sn = r.specialite_rel.nom if r.specialite_rel else 'Aucune'
        stats['specialties'][sn] = stats['specialties'].get(sn, 0) + 1

    def on_page_watermark(canvas, doc):
        canvas.saveState()
        logo_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'front-recrutement', 'public', 'img', 'logo.png'))
        if os.path.exists(logo_path):
            from reportlab.lib.units import mm
            w, h = 120*mm, 120*mm
            canvas.setFillAlpha(0.1)
            canvas.drawImage(logo_path, (842-w)/2, (595-h)/2, width=w, height=h, mask='auto')
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    elements = []
    styles = getSampleStyleSheet()

    logo_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'front-recrutement', 'public', 'img', 'logo.png'))
    if os.path.exists(logo_path):
        from reportlab.lib.units import mm
        logo_img = Image(logo_path, width=30*mm, height=30*mm)
        logo_img.hAlign = 'CENTER'
        elements.append(logo_img)
        elements.append(Spacer(1, 5))

    elements.append(Paragraph(title, styles['Title']))
    elements.append(Paragraph(f"Sous-titre: {subtitle}", styles['Normal']))
    elements.append(Paragraph(f"Généré le {datetime.now().strftime('%d/%m/%Y %H:%M')} | Total Recrues: {len(recruits)}", styles['Normal']))
    elements.append(Spacer(1, 15))

    elements.append(Paragraph("<b>RÉSUMÉ DES STATISTIQUES</b>", styles['Heading2']))
    elements.append(Spacer(1, 10))

    def create_stat_table(data_dict, title):
        data = [[title, 'Nombre']]
        for k, v in sorted(data_dict.items(), key=lambda item: item[1], reverse=True):
            data.append([k, str(v)])
        t = Table(data, colWidths=[140, 60])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
        ]))
        return t

    row1 = [
        create_stat_table(stats['zones'], 'Par Zone'),
        Spacer(20, 0),
        create_stat_table(stats['sex'], 'Par Sexe'),
        Spacer(20, 0),
        create_stat_table(stats['ages'], 'Par Tranche d\'Âge')
    ]
    elements.append(Table([row1], hAlign='LEFT'))
    elements.append(Spacer(1, 15))

    row2 = [
        create_stat_table(stats['diplomas'], 'Par Diplôme'),
        Spacer(20, 0),
        create_stat_table(stats['specialties'], 'Par Spécialité')
    ]
    elements.append(Table([row2], hAlign='LEFT'))

    elements.append(Spacer(1, 25))
    elements.append(Paragraph("<b>LISTE DÉTAILLÉE PAR DIPLÔME</b>", styles['Heading2']))
    elements.append(Spacer(1, 10))

    from collections import OrderedDict
    diploma_groups = OrderedDict()
    sorted_recruits = sorted(recruits, key=lambda x: (x.diplome.nom, x.nom))

    for r in sorted_recruits:
        dn = r.diplome.nom
        if dn not in diploma_groups:
            diploma_groups[dn] = []
        diploma_groups[dn].append(r)

    for diploma_name, group in diploma_groups.items():
        elements.append(Paragraph(f"<b>{diploma_name.upper()} (Total: {len(group)})</b>", styles['Heading3']))
        elements.append(Spacer(1, 5))

        data = [['Prénom', 'Nom', 'CNI', 'Sexe', 'Âge', 'Zone', 'Spécialité', 'Taille', 'Psycho', 'Statut']]
        for r in group:
            data.append([
                r.prenom,
                r.nom,
                r.numero_cni,
                r.genre,
                f"{r.age} ans",
                r.zone.nom_zone,
                r.specialite_rel.nom if r.specialite_rel else '',
                f"{r.taille}m",
                f"{r.psychotechnical_test.note}/{r.psychotechnical_test.max_note}" if r.psychotechnical_test else '',
                r.statut_medical
            ])

        t = Table(data, repeatRows=1, colWidths=[85, 80, 95, 60, 45, 95, 105, 45, 60, 60])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27ae60' if est_verte else '#c4d444')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white if est_verte else colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (2, 0), (4, -1), 'CENTER'),
            ('ALIGN', (7, 0), (9, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 20))

    doc.build(elements, onFirstPage=on_page_watermark, onLaterPages=on_page_watermark)
    buffer.seek(0)
    return send_file(buffer, download_name=filename, as_attachment=True)

@admin_api_bp.route('/user_card/<user_type>/<int:user_id>', methods=['GET'])
@login_required
def user_card(user_type, user_id):
    if not current_user.get_id().startswith('admin_'):
        abort(403)
        
    user = None
    role_name = ""
    full_name = ""
    username = ""
    
    if user_type == 'manager':
        user = Manager.query.get_or_404(user_id)
        role_name = "Manager (Superviseur)"
        full_name = user.nom
        username = user.email
    elif user_type == 'responsable':
        user = Zone.query.get_or_404(user_id)
        role_name = "Responsable de Zone"
        full_name = f"{user.grade_responsable} {user.nom_responsable}"
        username = user.identifiant_responsable
    elif user_type == 'doctor':
        user = Doctor.query.get_or_404(user_id)
        role_name = "Médecin Militaire"
        full_name = user.nom
        username = user.identifiant
    elif user_type == 'psychologist':
        user = Psychologist.query.get_or_404(user_id)
        role_name = "Chef Testeur"
        full_name = user.nom
        username = user.identifiant
    elif user_type == 'recruiter':
        user = Recruiter.query.get_or_404(user_id)
        role_name = "Recruteur"
        full_name = user.nom
        username = user.identifiant
    elif user_type == 'admin':
        user = SuperAdmin.query.get_or_404(user_id)
        role_name = "Administrateur"
        full_name = "Super Utilisateur"
        username = user.nom_utilisateur
    else:
        abort(404)

    password = request.args.get('password', '********')
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=(86*mm, 54*mm), 
                            leftMargin=3*mm, rightMargin=3*mm, 
                            topMargin=3*mm, bottomMargin=3*mm)
    
    elements = []
    getSampleStyleSheet()
    
    card_title_style = ParagraphStyle(
        'CardTitle',
        fontSize=9,
        alignment=1,
        textColor=colors.HexColor('#c4d444'),
        fontName='Helvetica-Bold',
        spaceAfter=3
    )
    
    label_style = ParagraphStyle(
        'Label',
        fontSize=6,
        textColor=colors.grey,
        leftIndent=0
    )
    
    value_style = ParagraphStyle(
        'Value',
        fontSize=8,
        textColor=colors.black,
        fontName='Helvetica-Bold',
        leftIndent=0
    )

    elements.append(Paragraph("RECRUTEMENT MILITAIRE", card_title_style))
    elements.append(Paragraph("CARTE D'ACCÈS DU PERSONNEL", 
                              ParagraphStyle('Sub', fontSize=6, alignment=1, spaceAfter=8, fontName='Helvetica-Bold')))
    
    table_data = [
        [Paragraph("NOM COMPLET :", label_style), Paragraph(full_name.upper(), value_style)],
        [Paragraph("RÔLE :", label_style), Paragraph(role_name.upper(), value_style)],
        [Paragraph("NOM D'UTILISATEUR :", label_style), Paragraph(username, value_style)],
        [Paragraph("MOT DE PASSE :", label_style), Paragraph(password, value_style)]
    ]
    
    col_widths = [26*mm, 52*mm]
    t = Table(table_data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.transparent),
    ]))
    elements.append(t)
    
    elements.append(Spacer(1, 4*mm))
    elements.append(Paragraph("DIVISION MOBILISATION - DOCUMENT CONFIDENTIEL", 
                              ParagraphStyle('Footer', fontSize=4.5, alignment=1, textColor=colors.grey)))
    
    doc.build(elements)
    buffer.seek(0)
    
    safe_name = "".join(c for c in full_name if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_').strip()
    safe_role = "".join(c for c in role_name if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_').strip()
    filename = f"carte_{safe_role}_{safe_name}.pdf"
    return send_file(buffer, download_name=filename, as_attachment=True)

@admin_api_bp.route('/all_user_cards', methods=['GET'])
@login_required
def all_user_cards():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    
    managers = Manager.query.all()
    zones = Zone.query.all()
    doctors = Doctor.query.all()
    psychologists = Psychologist.query.all()
    recruiters = Recruiter.query.all()
    
    all_data = []
    for m in managers: all_data.append(("Manager", m.nom, m.email))
    for z in zones: all_data.append(("Responsable", f"{z.grade_responsable} {z.nom_responsable}", z.identifiant_responsable))
    for d in doctors: all_data.append(("Médecin", d.nom, d.identifiant))
    for p in psychologists: all_data.append(("Chef Testeur", p.nom, p.identifiant))
    for r in recruiters: all_data.append(("Recruteur", r.nom, r.identifiant))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=(86*mm, 54*mm), 
                            leftMargin=3*mm, rightMargin=3*mm, 
                            topMargin=3*mm, bottomMargin=3*mm)
    
    elements = []
    getSampleStyleSheet()
    card_title_style = ParagraphStyle('CardTitle', fontSize=9, alignment=1, textColor=colors.HexColor('#c4d444'), fontName='Helvetica-Bold', spaceAfter=3)
    label_style = ParagraphStyle('Label', fontSize=6, textColor=colors.grey)
    value_style = ParagraphStyle('Value', fontSize=8, textColor=colors.black, fontName='Helvetica-Bold')

    from reportlab.platypus import PageBreak

    for role, name, uname in all_data:
        elements.append(Paragraph("RECRUTEMENT MILITAIRE", card_title_style))
        elements.append(Paragraph("CARTE D'ACCÈS DU PERSONNEL", ParagraphStyle('Sub', fontSize=6, alignment=1, spaceAfter=8, fontName='Helvetica-Bold')))
        
        table_data = [
            [Paragraph("NOM COMPLET :", label_style), Paragraph(name.upper(), value_style)],
            [Paragraph("RÔLE :", label_style), Paragraph(role.upper(), value_style)],
            [Paragraph("NOM D'UTILISATEUR :", label_style), Paragraph(uname, value_style)],
            [Paragraph("MOT DE PASSE :", label_style), Paragraph("********", value_style)]
        ]
        
        t = Table(table_data, colWidths=[26*mm, 52*mm])
        t.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 4*mm))
        elements.append(Paragraph("DIVISION MOBILISATION - DOCUMENT CONFIDENTIEL", ParagraphStyle('Footer', fontSize=4.5, alignment=1, textColor=colors.grey)))
        elements.append(PageBreak())

    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, download_name="toutes_les_cartes_utilisateurs.pdf", as_attachment=True)

