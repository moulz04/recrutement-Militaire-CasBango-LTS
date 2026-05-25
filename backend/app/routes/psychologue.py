from flask import Blueprint, render_template, request, redirect, url_for, flash, abort # type: ignore
from flask_login import login_required, current_user # type: ignore
from datetime import datetime, timezone
from app.extensions import db
from app.models import Recruit, Zone, PsychotechnicalTest, Diploma # type: ignore

bp = Blueprint('psychologue', __name__, url_prefix='/psychologue')

@bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.get_id().startswith('psychologist_'):
        return redirect(url_for('auth.login'))
        
    diploma_ids = request.args.getlist('diploma_ids', type=int)
    speciality_ids = request.args.getlist('speciality_ids', type=int)
    age_min = request.args.get('age_min', type=int)
    age_max = request.args.get('age_max', type=int)
    search_name = request.args.get('search_name', '').strip()
    search_cni = request.args.get('search_cni', '').strip().replace(' ', '')
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    zone = Zone.query.get(current_user.id_zone)
    query = Recruit.query.filter_by(id_zone=current_user.id_zone)
    
    if diploma_ids:
        query = query.filter(Recruit.id_diplome.in_(diploma_ids))
        
    if speciality_ids:
        query = query.filter(Recruit.id_specialite.in_(speciality_ids))

    if age_min or age_max:
        from datetime import date, timedelta
        today = date.today()
        
        if age_min:
            # Personne doit avoir au moins age_min ans -> née au plus tard il y a age_min ans
            try: max_birth_date = today.replace(year=today.year - age_min)
            except ValueError: max_birth_date = today.replace(year=today.year - age_min, day=28)
            query = query.filter(Recruit.date_naissance <= max_birth_date)
            
        if age_max:
            # Personne doit avoir au plus age_max ans -> née au plus tôt il y a (age_max + 1) ans + 1 jour
            try: min_birth_date = today.replace(year=today.year - (age_max + 1)) + timedelta(days=1)
            except ValueError: min_birth_date = today.replace(year=today.year - (age_max + 1), day=28) + timedelta(days=1)
            query = query.filter(Recruit.date_naissance >= min_birth_date)

    if search_cni:
        # Si on a 13 chiffres, on essaie de trouver la recrue exacte
        clean_cni = search_cni.replace(' ', '')
        if len(clean_cni) == 13:
            exact_recruit = Recruit.query.filter_by(id_zone=current_user.id_zone, numero_cni=clean_cni).first()
            if exact_recruit:
                return redirect(url_for('psychologue.evaluate_recruit', id=exact_recruit.id))
        query = query.filter(Recruit.numero_cni.ilike(f'%{search_cni}%'))

    if search_name:
        query = query.filter(
            (Recruit.prenom.ilike(f'%{search_name}%')) | 
            (Recruit.nom.ilike(f'%{search_name}%'))
        )
        
    pagination = query.order_by(Recruit.date_creation.desc()).paginate(page=page, per_page=per_page)
    recruits = pagination.items
    
    all_diplomas = Diploma.query.all()
    from app.models import Speciality
    all_specialities = Speciality.query.order_by(Speciality.nom).all()

    return render_template('psychologue/dashboard.html', 
                          recruits=recruits, 
                          pagination=pagination,
                          zone=zone, 
                          all_diplomas=all_diplomas,
                          all_specialities=all_specialities,
                          diploma_ids=diploma_ids,
                          speciality_ids=speciality_ids,
                          age_min=age_min,
                          age_max=age_max,
                          search_name=search_name,
                          search_cni=search_cni)

@bp.route('/evaluate/<int:id>', methods=['GET', 'POST'])
@login_required
def evaluate_recruit(id):
    if not current_user.get_id().startswith('psychologist_'):
        return redirect(url_for('auth.login'))
        
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        flash("Accès refusé.", "danger")
        return redirect(url_for('psychologue.dashboard'))

    if request.method == 'POST':
        note = request.form.get('note', type=int)
        max_note = 20
        commentaire = request.form.get('commentaire')
        
        if note is None or note < 0 or note > max_note:
            flash(f"La note doit être un entier compris entre 0 et {max_note}.", "danger")
            return redirect(url_for('psychologue.evaluate_recruit', id=id))

        test = recruit.psychotechnical_test
        if not test:
            test = PsychotechnicalTest(id_recrue=recruit.id)
            db.session.add(test)
        
        test.note = float(note)
        test.max_note = max_note
        test.commentaire = commentaire
        test.nom_psychologue = current_user.nom
        test.date_test = datetime.now(timezone.utc).replace(tzinfo=None)
        
        # Sync to recruit model for direct access
        recruit.note_psychotechnique = float(note)
        
        db.session.commit()
        
        try:
            from app.extensions import socketio
            socketio.emit('psycho_update', {
                'id': recruit.id,
                'id_zone': recruit.id_zone,
                'note': recruit.note_psychotechnique
            })
        except Exception as e:
            print("SocketIO Error:", e)
            
        flash(f'Test psychotechnique enregistré pour {recruit.prenom} {recruit.nom} ({note}/{max_note})', 'success')
        return redirect(url_for('psychologue.dashboard'))
    
    return render_template('psychologue/evaluate.html', recruit=recruit)

@bp.route('/recruit/<int:id>')
@login_required
def view_recruit(id):
    if not current_user.get_id().startswith('psychologist_'):
        abort(403)
    recruit = Recruit.query.get_or_404(id)
    if recruit.id_zone != current_user.id_zone:
        flash("Accès refusé : Cette recrue n'appartient pas à votre zone.", "danger")
        return redirect(url_for('psychologue.dashboard'))
    return render_template('responsable/view.html', recruit=recruit)
