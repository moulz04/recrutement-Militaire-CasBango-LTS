from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, abort # type: ignore
from app.extensions import db
from app.models import Recruit, Zone, MedicalInfo, Diploma, Manager, Doctor, SuperAdmin, Psychologist, Recruiter # type: ignore
from flask_login import login_required, current_user # type: ignore
from reportlab.lib.pagesizes import A4, landscape # type: ignore
from reportlab.lib import colors # type: ignore
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image # type: ignore
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle # type: ignore
from reportlab.lib.units import mm # type: ignore
import pandas as pd # type: ignore
from datetime import datetime
import io
import os

bp = Blueprint('admin', __name__, url_prefix='/admin')

@bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.get_id().startswith('admin_'):
        return redirect(url_for('auth.login'))
    return redirect(url_for('admin.user_management'))
    
    # Statistics calculation
    from app.models import Speciality, Diploma
    
    # Specialities stats
    spec_assigned = db.session.query(Speciality.nom, db.func.count(Recruit.id))\
        .join(Recruit, Recruit.id_specialite == Speciality.id)\
        .group_by(Speciality.nom).all()
    specialities_stats = {name: count for name, count in spec_assigned}
    
    no_spec_count = Recruit.query.filter(Recruit.id_specialite == None).count()
    if no_spec_count > 0:
        specialities_stats["Aucune"] = no_spec_count
    
    gender_query = db.session.query(Recruit.genre, db.func.count(Recruit.id))\
        .group_by(Recruit.genre).all()

    aptitude_query = db.session.query(Recruit.statut_medical, db.func.count(Recruit.id))\
        .group_by(Recruit.statut_medical).all()
        
    aptitude_stats = {str(status): count for status, count in aptitude_query}
    total_assessed = aptitude_stats.get('Apte', 0) + aptitude_stats.get('Inapte', 0)
    success_rate = (aptitude_stats.get('Apte', 0) / total_assessed * 100) if total_assessed > 0 else 0

    diploma_query = db.session.query(Diploma.nom, db.func.count(Recruit.id))\
        .join(Recruit).group_by(Diploma.nom).all()

    # Age stats
    all_recruits = Recruit.query.all()
    age_bins = {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0}
    for r in all_recruits:
        age = r.age
        if age is not None:
            if age <= 20: age_bins["18-20"] += 1
            elif age <= 25: age_bins["21-25"] += 1
            elif age <= 30: age_bins["26-30"] += 1
            else: age_bins["31+"] += 1

    stats = {
        'total_recruits': len(all_recruits),
        'total_zones': len(zones),
        'specialities': specialities_stats,
        'genders': {g: c for g, c in gender_query},
        'diplomas': {d: c for d, c in diploma_query},
        'aptitude': aptitude_stats,
        'ages': age_bins,
        'success_rate': float(f"{success_rate:.1f}")
    }
    return render_template('manager/dashboard.html', zones=zones, stats=stats)

@bp.route('/users')
@login_required
def user_management():
    if not current_user.get_id().startswith('admin_'):
        return redirect(url_for('auth.login'))
    
    managers = Manager.query.all()
    zones = Zone.query.all()
    doctors = Doctor.query.all()
    psychologists = Psychologist.query.all()
    recruiters = Recruiter.query.all()
    admins = SuperAdmin.query.all()
    
    return render_template('admin/users.html', 
                          managers=managers, 
                          zones=zones, 
                          doctors=doctors,
                          psychologists=psychologists,
                          recruiters=recruiters,
                          admins=admins)

@bp.route('/user_card/<user_type>/<int:user_id>')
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
    # Card size: 86mm x 54mm (standard ID card)
    doc = SimpleDocTemplate(buffer, pagesize=(86*mm, 54*mm), 
                            leftMargin=3*mm, rightMargin=3*mm, 
                            topMargin=3*mm, bottomMargin=3*mm)
    
    elements = []
    getSampleStyleSheet()
    
    # Custom styles
    card_title_style = ParagraphStyle(
        'CardTitle',
        fontSize=9,
        alignment=1, # Center
        textColor=colors.HexColor('#c4d444'), # military-accent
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

    # Content
    elements.append(Paragraph("RECRUTEMENT MILITAIRE", card_title_style))
    elements.append(Paragraph("CARTE D'ACCÈS DU PERSONNEL", 
                              ParagraphStyle('Sub', fontSize=6, alignment=1, spaceAfter=8, fontName='Helvetica-Bold')))
    
    # Data Table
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
    
    # Sanitize filename components
    safe_name = "".join(c for c in full_name if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_').strip()
    safe_role = "".join(c for c in role_name if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_').strip()
    filename = f"carte_{safe_role}_{safe_name}.pdf"
    return send_file(buffer, download_name=filename, as_attachment=True)

@bp.route('/all_user_cards')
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

@bp.route('/add_manager', methods=['POST'])
@login_required
def add_manager():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    name = request.form.get('nom')
    email = request.form.get('email')
    password = request.form.get('mot_de_passe')
    
    if Manager.query.filter_by(email=email).first():
        flash('Email déjà utilisé par un manager.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    new_manager = Manager(nom=name, email=email)
    new_manager.set_password(password)
    db.session.add(new_manager)
    db.session.commit()
    flash(f'Manager {name} créé avec succès.', 'success')
    return redirect(url_for('admin.user_management'))

@bp.route('/add_zone', methods=['POST'])
@login_required
def add_zone():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    name = request.form.get('nom_zone')
    responsable_name = request.form.get('nom_responsable')
    responsable_username = request.form.get('identifiant_responsable')
    responsable_grade = request.form.get('grade_responsable')
    responsable_phone = request.form.get('telephone_responsable')
    manager_id = request.form.get('manager_id', type=int)
    quota_masculin = request.form.get('quota_masculin', 500, type=int)
    quota_feminin = request.form.get('quota_feminin', 100, type=int)
    password = request.form.get('mot_de_passe')
    
    if Zone.query.filter_by(identifiant_responsable=responsable_username).first():
        flash('Ce nom d\'utilisateur est déjà utilisé.', 'danger')
        return redirect(url_for('admin.user_management'))
    
    if Zone.query.filter_by(telephone_responsable=responsable_phone).first():
        flash('Ce numéro de téléphone est déjà utilisé par une zone.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    new_zone = Zone(
        nom_zone=name,
        nom_responsable=responsable_name,
        identifiant_responsable=responsable_username,
        grade_responsable=responsable_grade,
        telephone_responsable=responsable_phone,
        id_manager=manager_id,
        quota_masculin=quota_masculin,
        quota_feminin=quota_feminin
    )
    new_zone.set_password(password)
    db.session.add(new_zone)
    db.session.commit()
    
    try:
        from app import socketio
        socketio.emit('new_zone', {
            'manager_id': manager_id,
            'nom_zone': name,
            'responsable': responsable_name
        })
    except Exception as e:
        pass

    flash(f'Zone {name} créée avec succès.', 'success')
    return redirect(url_for('admin.user_management'))

@bp.route('/add_doctor', methods=['POST'])
@login_required
def add_doctor():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    name = request.form.get('nom')
    matricule = request.form.get('identifiant')
    phone = request.form.get('telephone')
    zone_id = request.form.get('id_zone', type=int)
    password = request.form.get('mot_de_passe')
    
    if Doctor.query.filter_by(identifiant=matricule).first():
        flash('Ce matricule est déjà utilisé.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    new_doctor = Doctor(nom=name, identifiant=matricule, telephone=phone, id_zone=zone_id)
    new_doctor.set_password(password)
    db.session.add(new_doctor)
    db.session.commit()

    try:
        from app import socketio
        socketio.emit('new_actor', {'zone_id': zone_id, 'nom': name, 'role': 'Médecin'})
    except Exception:
        pass

    flash(f'Médecin {name} ajouté avec succès.', 'success')
    return redirect(url_for('admin.user_management'))

@bp.route('/add_psychologist', methods=['POST'])
@login_required
def add_psychologist():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    name = request.form.get('nom')
    username = request.form.get('identifiant')
    phone = request.form.get('telephone')
    zone_id = request.form.get('id_zone', type=int)
    password = request.form.get('mot_de_passe')
    
    if Psychologist.query.filter_by(identifiant=username).first():
        flash('Ce nom d\'utilisateur est déjà utilisé par un Chef Testeur.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    new_psychologist = Psychologist(nom=name, identifiant=username, telephone=phone, id_zone=zone_id)
    new_psychologist.set_password(password)
    db.session.add(new_psychologist)
    db.session.commit()

    try:
        from app import socketio
        socketio.emit('new_actor', {'zone_id': zone_id, 'nom': name, 'role': 'Chef Testeur'})
    except Exception:
        pass

    flash(f'Chef Testeur {name} ajouté avec succès.', 'success')
    return redirect(url_for('admin.user_management'))

@bp.route('/add_recruiter', methods=['POST'])
@login_required
def add_recruiter():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    name = request.form.get('nom')
    identifiant = request.form.get('identifiant')
    telephone = request.form.get('telephone')
    id_zone = request.form.get('id_zone', type=int)
    password = request.form.get('mot_de_passe')
    
    if Recruiter.query.filter_by(identifiant=identifiant).first():
        flash('Identifiant déjà utilisé.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    new_recruiter = Recruiter(nom=name, identifiant=identifiant, telephone=telephone, id_zone=id_zone)
    new_recruiter.set_password(password)
    db.session.add(new_recruiter)
    db.session.commit()

    try:
        from app import socketio
        socketio.emit('new_actor', {'zone_id': id_zone, 'nom': name, 'role': 'Recruteur'})
    except Exception:
        pass

    flash(f'Recruteur {name} ajouté avec succès.', 'success')
    return redirect(url_for('admin.user_management'))

@bp.route('/update_user', methods=['POST'])
@login_required
def update_user():
    if not current_user.get_id().startswith('admin_'):
        abort(403)
    user_type = request.form.get('user_type')
    user_id = request.form.get('user_id', type=int)
    new_username = request.form.get('nom_utilisateur')
    new_password = request.form.get('mot_de_passe')
    new_zone_id = request.form.get('id_zone', type=int)
    name = request.form.get('nom')
    responsable_name = request.form.get('nom_responsable')
    responsable_grade = request.form.get('grade_responsable')
    responsable_phone = request.form.get('telephone_responsable')
    manager_id = request.form.get('manager_id', type=int)
    quota_masculin = request.form.get('quota_masculin', type=int)
    quota_feminin = request.form.get('quota_feminin', type=int)
    phone = request.form.get('telephone')
    
    user = None
    if user_type == 'manager':
        user = Manager.query.get(user_id)
        if new_username: user.email = new_username
        if name: user.nom = name
    elif user_type == 'admin':
        user = SuperAdmin.query.get(user_id)
        if new_username: user.nom_utilisateur = new_username
    elif user_type == 'responsable':
        user = Zone.query.get(user_id)
        if new_username: user.identifiant_responsable = new_username
        if name: user.nom_zone = name
        if responsable_name: user.nom_responsable = responsable_name
        if responsable_grade: user.grade_responsable = responsable_grade
        if responsable_phone: user.telephone_responsable = responsable_phone
        if manager_id: user.id_manager = manager_id
        if quota_masculin is not None: user.quota_masculin = quota_masculin
        if quota_feminin is not None: user.quota_feminin = quota_feminin
    elif user_type == 'doctor':
        user = Doctor.query.get(user_id)
        if new_username: user.identifiant = new_username
        if new_zone_id: user.id_zone = new_zone_id
        if name: user.nom = name
        if phone: user.telephone = phone
    elif user_type == 'psychologist':
        user = Psychologist.query.get(user_id)
        if new_username: user.identifiant = new_username
        if new_zone_id: user.id_zone = new_zone_id
        if name: user.nom = name
        if phone: user.telephone = phone
    elif user_type == 'recruiter':
        user = Recruiter.query.get(user_id)
        if new_username: user.identifiant = new_username
        if new_zone_id: user.id_zone = new_zone_id
        if name: user.nom = name
        if phone: user.telephone = phone
    else:
        flash('Type d\'utilisateur inconnu.', 'danger')
        return redirect(url_for('admin.user_management'))
        
    if user and new_password:
        user.set_password(new_password)
        
    db.session.commit()
    flash('Profil utilisateur mis à jour avec succès.', 'success')
    return redirect(url_for('admin.user_management'))



@bp.route('/export/excel')
@login_required
def export_excel():
    zone_id = request.args.get('zone', type=int)
    status = request.args.get('status')
    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    min_age = request.args.get('min_age', type=int)
    max_age = request.args.get('max_age', type=int)
    min_grade = request.args.get('min_grade', type=int)
    max_grade = request.args.get('max_grade', type=int)
    genre = request.args.get('genre')
    est_verte = request.args.get('est_verte', type=int) # 1 for True, 0 for False or None for all
    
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
    # Sanitize filename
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

@bp.route('/export/pdf')
@login_required
def export_pdf():
    zone_id = request.args.get('zone', type=int)
    status = request.args.get('status')
    diploma_id = request.args.get('diploma_id', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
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

    if diploma_id:
        diploma = Diploma.query.get(diploma_id)
        if diploma:
            query = query.filter_by(id_diplome=diploma_id)
            title += f" - {diploma.nom}"
            status_name += f"_{diploma.nom}"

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

    # Statistics Calculation
    stats = {
        'zones': {},
        'sex': {'Masculin': 0, 'Féminin': 0},
        'ages': {"18-20": 0, "21-25": 0, "26-30": 0, "31+": 0},
        'diplomas': {},
        'specialties': {}
    }
    
    for r in recruits:
        # Zone
        zn = r.zone.nom_zone
        stats['zones'][zn] = stats['zones'].get(zn, 0) + 1
        
        # Sex
        genre_label = r.genre
        stats['sex'][genre_label] = stats['sex'].get(genre_label, 0) + 1
        
        # Age
        age = r.age
        if age:
            if age <= 20: stats['ages']["18-20"] += 1
            elif age <= 25: stats['ages']["21-25"] += 1
            elif age <= 30: stats['ages']["26-30"] += 1
            else: stats['ages']["31+"] += 1
            
        # Diploma
        dn = r.diplome.nom
        stats['diplomas'][dn] = stats['diplomas'].get(dn, 0) + 1
        
        # Specialty
        sn = r.specialite_rel.nom if r.specialite_rel else 'Aucune'
        stats['specialties'][sn] = stats['specialties'].get(sn, 0) + 1

    # Watermark Callback for each page
    def on_page_watermark(canvas, doc):
        canvas.saveState()
        logo_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'frontend', 'static', 'img', 'logo.png'))
        if os.path.exists(logo_path):
            # Centering on A4 Landscape (842 x 595)
            # Size 120mm x 120mm
            from reportlab.lib.units import mm
            w, h = 120*mm, 120*mm
            canvas.setFillAlpha(0.1)
            canvas.drawImage(logo_path, (842-w)/2, (595-h)/2, width=w, height=h, mask='auto')
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    elements = []
    styles = getSampleStyleSheet()
    
    # Header with Logo
    # Path relative to the file admin.py being in app/routes
    # So we go up 2 dirs then static/img/logo.png
    logo_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'frontend', 'static', 'img', 'logo.png'))
    if os.path.exists(logo_path):
        from reportlab.lib.units import mm
        logo_img = Image(logo_path, width=30*mm, height=30*mm)
        logo_img.hAlign = 'CENTER'
        elements.append(logo_img)
        elements.append(Spacer(1, 5))

    # Header Text
    elements.append(Paragraph(title, styles['Title']))
    elements.append(Paragraph(f"Sous-titre: {subtitle}", styles['Normal']))
    elements.append(Paragraph(f"Généré le {datetime.now().strftime('%d/%m/%Y %H:%M')} | Total Recrues: {len(recruits)}", styles['Normal']))
    elements.append(Spacer(1, 15))

    # Summary Tables Section
    elements.append(Paragraph("<b>RÉSUMÉ DES STATISTIQUES</b>", styles['Heading2']))
    elements.append(Spacer(1, 10))

    # Helper function to create small stat tables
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

    # Group stats in rows of tables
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
    
    # Group recruits by diploma
    # We sort them by diploma name first to ensure consistent grouping
    from collections import OrderedDict
    diploma_groups = OrderedDict()
    
    # Pre-sorting by diploma and then name
    sorted_recruits = sorted(recruits, key=lambda x: (x.diplome.nom, x.nom))
    
    for r in sorted_recruits:
        dn = r.diplome.nom
        if dn not in diploma_groups:
            diploma_groups[dn] = []
        diploma_groups[dn].append(r)

    for diploma_name, group in diploma_groups.items():
        elements.append(Paragraph(f"<b>{diploma_name.upper()} (Total: {len(group)})</b>", styles['Heading3']))
        elements.append(Spacer(1, 5))

        # Main Table Data for this group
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
        
        # Main Table Styling
        # Landscape A4 is 842 pts. Margins 30+30 = 60. Net = 782.
        # Removed Diploma column since it's the header
        t = Table(data, repeatRows=1, colWidths=[85, 80, 95, 60, 45, 95, 105, 45, 60, 60])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27ae60' if est_verte else '#c4d444')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white if est_verte else colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (2, 0), (4, -1), 'CENTER'), # CNI, Sexe, Age
            ('ALIGN', (7, 0), (9, -1), 'CENTER'), # Taille, Psycho, Statut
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
