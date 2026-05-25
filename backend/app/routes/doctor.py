from flask import Blueprint, render_template, request, redirect, url_for, flash # type: ignore
from flask_login import login_required, current_user # type: ignore
from datetime import datetime
from app.extensions import db
from app.models import Recruit, Zone, MedicalInfo, Diploma # type: ignore

bp = Blueprint('doctor', __name__, url_prefix='/doctor')

@bp.route('/assessments')
@login_required
def medical_assessment_list():
    if not current_user.get_id().startswith('doctor_'):
        return redirect(url_for('auth.login'))
        
    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    age_min = request.args.get('age_min', type=int)
    age_max = request.args.get('age_max', type=int)
    search_name = request.args.get('search_name', '').strip()
    search_cni = request.args.get('search_cni', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    # Clean CNI search to get digits only
    clean_cni = ''.join(filter(str.isdigit, search_cni))
    zone = Zone.query.get(current_user.id_zone)
    
    # Direct CNI match redirection if 13 digits
    if len(clean_cni) == 13:
        recruit = Recruit.query.filter_by(numero_cni=clean_cni, id_zone=current_user.id_zone).first()
        if recruit:
            return redirect(url_for('doctor.evaluate_recruit', id=recruit.id))
        else:
            flash(f"Aucune recrue trouvée avec le CNI {search_cni}", "warning")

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
        from datetime import date, timedelta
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
    recruits = pagination.items
    
    all_diplomas = Diploma.query.all()
    all_diplomas = sorted(all_diplomas, key=lambda d: (d.nom != 'CFEE', d.nom))
    from app.models import Speciality
    all_specialities = Speciality.query.order_by(Speciality.nom).all()

    return render_template('doctor/assessment_list.html', 
                         recruits=recruits, 
                         pagination=pagination,
                         zone=zone, 
                         all_diplomas=all_diplomas,
                         all_specialities=all_specialities,
                         diploma_ids=diploma_ids,
                         speciality_ids=speciality_ids,
                         search_name=search_name,
                         search_cni=search_cni,
                         age_min=age_min,
                         age_max=age_max)

@bp.route('/evaluate/<int:id>', methods=['GET', 'POST'])
@login_required
def evaluate_recruit(id):
    if not current_user.get_id().startswith('doctor_'):
        return redirect(url_for('auth.login'))
        
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        flash("Accès refusé : Cette recrue n'appartient pas à votre zone.", "danger")
        return redirect(url_for('doctor.medical_assessment_list'))

    if request.method == 'POST':
        recruit.statut_medical = request.form.get('statut')
        medical_info = recruit.medical_info
        if not medical_info:
            medical_info = MedicalInfo(id_recrue=recruit.id)
            db.session.add(medical_info)
        
        medical_info.date_visite = datetime.strptime(request.form.get('date_visite'), '%Y-%m-%d')
        medical_info.date_decision = datetime.now().date()
        medical_info.motif_inaptitude = request.form.get('motif')
        medical_info.nom_medecin = current_user.nom # Auto-fill with the connected doctor's name
        
        db.session.commit()
        
        try:
            from app import socketio
            socketio.emit('medical_update', {
                'id': recruit.id,
                'id_zone': recruit.id_zone,
                'statut': recruit.statut_medical
            })
        except Exception as e:
            print("SocketIO Error:", e)
            
        flash(f'Statut médical mis à jour pour {recruit.prenom}', 'success')
        return redirect(url_for('doctor.medical_assessment_list'))
    
    return render_template('manager/medical.html', recruit=recruit, now=datetime.now())
