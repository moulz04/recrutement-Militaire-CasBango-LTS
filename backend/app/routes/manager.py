from flask import Blueprint, render_template, request, redirect, url_for, flash, abort # type: ignore
from flask_login import login_required, current_user # type: ignore
from app.extensions import db
from app.models import Manager, Zone, Recruit # type: ignore

bp = Blueprint('manager', __name__, url_prefix='/manager')

@bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.get_id().startswith('manager_'):
        return redirect(url_for('responsable.list_recruits'))
        
    zones = Zone.query.filter_by(id_manager=current_user.id).all()
    
    # Statistics calculation
    from app.models import Speciality
    # Get counts for assigned specialities
    spec_assigned = db.session.query(Speciality.nom, db.func.count(Recruit.id))\
        .join(Recruit, Recruit.id_specialite == Speciality.id)\
        .join(Zone, Recruit.id_zone == Zone.id)\
        .filter(Zone.id_manager == current_user.id)\
        .group_by(Speciality.nom).all()
        
    specialities_stats = {name: count for name, count in spec_assigned}
    
    # Get count for recruits without specialty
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
        
    aptitude_stats: dict[str, int] = {str(status): count for status, count in aptitude_query}
    total_assessed = aptitude_stats.get('Apte', 0) + aptitude_stats.get('Inapte', 0)
    success_rate = (aptitude_stats.get('Apte', 0) / total_assessed * 100) if total_assessed > 0 else 0

    from app.models import Diploma # type: ignore
    diploma_query = db.session.query(Diploma.nom, db.func.count(Recruit.id))\
        .join(Recruit).join(Zone).filter(Zone.id_manager == current_user.id)\
        .group_by(Diploma.nom).all()

    # Age stats
    all_recruits = Recruit.query.join(Zone).filter(Zone.id_manager == current_user.id).all()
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

@bp.route('/zones')
@login_required
def list_zones():
    if not current_user.get_id().startswith('manager_'):
        abort(403)
    zones = Zone.query.filter_by(id_manager=current_user.id).all()
    return render_template('manager/zones.html', zones=zones)

@bp.route('/toggle_zone/<int:id>')
@login_required
def toggle_zone(id):
    if not current_user.get_id().startswith('manager_'):
        abort(403)
    zone = Zone.query.get_or_404(id)
    zone.est_actif = not zone.est_actif
    db.session.commit()
    status = "activée" if zone.est_actif else "désactivée"
    flash(f'Zone {zone.nom_zone} {status} avec succès.', 'success')
    return redirect(url_for('manager.list_zones'))

@bp.route('/options', methods=['GET', 'POST'])
@login_required
def manage_options():
    if not current_user.get_id().startswith('manager_'):
        abort(403)
    
    from app.models import Diploma, Speciality
    
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add_diploma':
            name = request.form.get('nom_diplome')
            if name:
                try:
                    new_d = Diploma(nom=name)
                    db.session.add(new_d)
                    db.session.commit()
                    flash(f'Diplôme "{name}" ajouté.', 'success')
                except:
                    db.session.rollback()
                    flash('Erreur : ce diplôme existe déjà.', 'danger')
        elif action == 'add_speciality':
            name = request.form.get('nom_specialite')
            if name:
                try:
                    new_s = Speciality(nom=name)
                    db.session.add(new_s)
                    db.session.commit()
                    flash(f'Spécialité "{name}" ajoutée.', 'success')
                except:
                    db.session.rollback()
                    flash('Erreur : cette spécialité existe déjà.', 'danger')
        elif action == 'delete_diploma':
            id = request.form.get('id', type=int)
            d = Diploma.query.get(id)
            if d:
                if d.recrues:
                    flash('Impossible de supprimer ce diplôme car des recrues y sont rattachées.', 'danger')
                else:
                    db.session.delete(d)
                    db.session.commit()
                    flash('Diplôme supprimé.', 'success')
        elif action == 'delete_speciality':
            id = request.form.get('id', type=int)
            s = Speciality.query.get(id)
            if s:
                if s.recrues:
                    flash('Impossible de supprimer cette spécialité car des recrues y sont rattachées.', 'danger')
                else:
                    db.session.delete(s)
                    db.session.commit()
                    flash('Spécialité supprimée.', 'success')
                
    diplomas = Diploma.query.all()
    specialities = Speciality.query.all()
    return render_template('manager/options.html', diplomas=diplomas, specialities=specialities)
