from app.extensions import db
from datetime import datetime, timezone

class Diploma(db.Model):
    __tablename__ = 'diplomes'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(50), unique=True, nullable=False)
    recrues = db.relationship('Recruit', backref='diplome', lazy=True)

class Speciality(db.Model):
    __tablename__ = 'specialites'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), unique=True, nullable=False)
    recrues = db.relationship('Recruit', backref='specialite_rel', lazy=True)

class Recruit(db.Model):
    __tablename__ = 'recrues'
    id = db.Column(db.Integer, primary_key=True)
    id_zone = db.Column(db.Integer, db.ForeignKey('zones.id'), nullable=False)
    prenom = db.Column(db.String(100), nullable=False, index=True)
    nom = db.Column(db.String(100), nullable=False, index=True)
    adresse = db.Column(db.String(255), nullable=False)
    date_naissance = db.Column(db.Date, nullable=False)
    lieu_naissance = db.Column(db.String(100), nullable=False)
    taille = db.Column(db.Float, nullable=False)
    groupe_sanguin = db.Column(db.String(5), nullable=False)
    telephone = db.Column(db.String(20), nullable=False, index=True)
    numero_cni = db.Column(db.String(30), unique=True, nullable=False)
    id_diplome = db.Column(db.Integer, db.ForeignKey('diplomes.id'), nullable=False)
    id_specialite = db.Column(db.Integer, db.ForeignKey('specialites.id'), nullable=True)
    genre = db.Column(db.String(10), nullable=False)
    statut_medical = db.Column(db.String(20), default='En attente', index=True)
    note_psychotechnique = db.Column(db.Float, nullable=True)
    est_verte = db.Column(db.Boolean, default=False)
    date_creation = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), index=True)
    
    medical_info = db.relationship('MedicalInfo', backref='recrue', uselist=False)
    psychotechnical_test = db.relationship('PsychotechnicalTest', backref='recrue', uselist=False)

    @property
    def age(self):
        if not self.date_naissance:
            return None
        today = datetime.now(timezone.utc).date()
        return today.year - self.date_naissance.year - ((today.month, today.day) < (self.date_naissance.month, self.date_naissance.day))
