import sys
import os
sys.path.append(os.getcwd())

try:
    from app import create_app
    app = create_app()
    with app.app_context():
        from app.models import SuperAdmin, Recruiter, Recruit, Zone, Manager, Doctor, Psychologist
        print("Models imported successfully")
        admin = SuperAdmin.query.first()
        print(f"Admin found: {admin.nom_utilisateur if admin else 'None'}")
        recruiters = Recruiter.query.all()
        print(f"Recruiters found: {len(recruiters)}")
        
        # Test routes import
        from app.routes.admin import bp as admin_bp
        from app.routes.auth import bp as auth_bp
        from app.routes.recruteur import bp as recruteur_bp
        print("Blueprints imported successfully")
except Exception as e:
    import traceback
    traceback.print_exc()
