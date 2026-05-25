from flask import Flask, jsonify, render_template, redirect, url_for
from app.config import Config
from app.extensions import db, migrate, login_manager, socketio, ma, bcrypt
from flask_cors import CORS

__all__ = ['create_app', 'db', 'migrate', 'login_manager', 'socketio', 'ma', 'bcrypt']

def create_app(config_class=Config):
    app = Flask(__name__, 
                template_folder='../../front-recrutement/dist/front-recrutement/browser', 
                static_folder='../../front-recrutement/dist/front-recrutement/browser',
                static_url_path='')
    app.config.from_object(config_class)
    
    @app.template_filter('format_phone')
    def format_phone(value):
        if not value:
            return ""
        # Format for Senegal: XX XXX XX XX
        s = str(value)
        if len(s) == 9:
            return f"{s[:2]} {s[2:5]} {s[5:7]} {s[7:]}"
        return s

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    ma.init_app(app)
    bcrypt.init_app(app)
    socketio.init_app(app, cors_allowed_origins="*")
    CORS(app)

    from app.models import Manager, Zone, SuperAdmin, Doctor, Psychologist, Recruiter
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    @event.listens_for(Session, 'after_commit')
    def receive_after_commit(session):
        try:
            socketio.emit('data_updated', {'action': 'sync'})
        except Exception:
            pass

    @login_manager.user_loader
    def load_user(user_id):
        if not user_id:
            return None
        try:
            if user_id.startswith('admin_'):
                return SuperAdmin.query.get(int(user_id.replace('admin_', '')))
            elif user_id.startswith('manager_'):
                return Manager.query.get(int(user_id.replace('manager_', '')))
            elif user_id.startswith('responsable_'):
                return Zone.query.get(int(user_id.replace('responsable_', '')))
            elif user_id.startswith('doctor_'):
                return Doctor.query.get(int(user_id.replace('doctor_', '')))
            elif user_id.startswith('psychologist_'):
                return Psychologist.query.get(int(user_id.replace('psychologist_', '')))
            elif user_id.startswith('recruiter_'):
                return Recruiter.query.get(int(user_id.replace('recruiter_', '')))
        except (ValueError, TypeError):
            return None
        return None

    # Register API Blueprints
    from app.routes.api.recruits import recruits_bp
    from app.routes.api.auth import auth_bp
    from app.routes.api.admin import admin_api_bp
    from app.routes.api.manager import manager_api_bp
    from app.routes.api.responsable import responsable_api_bp
    from app.routes.api.doctor import doctor_api_bp
    from app.routes.api.psychologue import psychologue_api_bp
    from app.routes.api.recruteur import recruteur_api_bp
    
    app.register_blueprint(recruits_bp, url_prefix='/api/recruits')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(admin_api_bp, url_prefix='/api/admin')
    app.register_blueprint(manager_api_bp, url_prefix='/api/manager')
    app.register_blueprint(responsable_api_bp, url_prefix='/api/responsable')
    app.register_blueprint(doctor_api_bp, url_prefix='/api/doctor')
    app.register_blueprint(psychologue_api_bp, url_prefix='/api/psychologue')
    app.register_blueprint(recruteur_api_bp, url_prefix='/api/recruteur')

    @app.route('/health')
    def health():
        return jsonify({"status": "healthy", "service": "military-recruitment-backend"})

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def catch_all(path):
        import os
        if path and os.path.exists(os.path.join(app.static_folder, path)):
            return app.send_static_file(path)
        
        for filename in ['index.csr.html', 'index.html']:
            if os.path.exists(os.path.join(app.static_folder, filename)):
                return app.send_static_file(filename)
                
        return jsonify({"message": "Frontend not found. Please build the Angular app."}), 404

    return app
