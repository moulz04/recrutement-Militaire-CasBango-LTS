from app import create_app
from app.models import Speciality, Recruit
app = create_app()
with app.app_context():
    count_specs = Speciality.query.count()
    count_recruits = Recruit.query.count()
    recruits_with_spec = Recruit.query.filter(Recruit.id_specialite != None).count()
    print(f"SPECIALITIES: {count_specs}")
    print(f"RECRUITS: {count_recruits}")
    print(f"RECRUITS WITH ID_SPECIALITE: {recruits_with_spec}")
