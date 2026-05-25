from app.extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class Zone(UserMixin, db.Model):
    __tablename__ = 'zones'
    id = db.Column(db.Integer, primary_key=True)
    id_manager = db.Column(db.Integer, db.ForeignKey('gestionnaires.id'), nullable=False)
    nom_zone = db.Column(db.String(100), nullable=False)
    nom_responsable = db.Column(db.String(100), nullable=False)
    grade_responsable = db.Column(db.String(50), nullable=False)
    identifiant_responsable = db.Column(db.String(50), unique=True, nullable=False)
    telephone_responsable = db.Column(db.String(20), unique=True, nullable=False)
    hash_mot_de_passe_responsable = db.Column(db.String(255), nullable=False)
    est_actif = db.Column(db.Boolean, default=True)
    quota_masculin = db.Column(db.Integer, default=500)
    quota_feminin = db.Column(db.Integer, default=100)
    recrues = db.relationship('Recruit', backref='zone', lazy=True)
    
    # Relationships with staff
    medecins_rel = db.relationship('Doctor', backref='zone_rel', lazy=True)
    psychologues_rel = db.relationship('Psychologist', backref='zone_rel', lazy=True)
    recruteurs_rel = db.relationship('Recruiter', backref='zone_rel', lazy=True)

    def get_id(self):
        return f'responsable_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe_responsable = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe_responsable, password)
