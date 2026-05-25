from app.extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class Manager(UserMixin, db.Model):
    __tablename__ = 'gestionnaires'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    hash_mot_de_passe = db.Column(db.String(255), nullable=False)
    zones = db.relationship('Zone', backref='manager_rel', lazy=True)

    def get_id(self):
        return f'manager_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe, password)

class SuperAdmin(UserMixin, db.Model):
    __tablename__ = 'super_administrateurs'
    id = db.Column(db.Integer, primary_key=True)
    nom_utilisateur = db.Column(db.String(50), unique=True, nullable=False)
    hash_mot_de_passe = db.Column(db.String(255), nullable=False)

    def get_id(self):
        return f'admin_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe, password)

class Doctor(UserMixin, db.Model):
    __tablename__ = 'medecins'
    id = db.Column(db.Integer, primary_key=True)
    id_zone = db.Column(db.Integer, db.ForeignKey('zones.id'), nullable=False)
    nom = db.Column(db.String(100), nullable=False)
    identifiant = db.Column(db.String(50), unique=True, nullable=False)
    telephone = db.Column(db.String(20), nullable=True)
    hash_mot_de_passe = db.Column(db.String(255), nullable=False)

    def get_id(self):
        return f'doctor_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe, password)

class Psychologist(UserMixin, db.Model):
    __tablename__ = 'psychologues'
    id = db.Column(db.Integer, primary_key=True)
    id_zone = db.Column(db.Integer, db.ForeignKey('zones.id'), nullable=False)
    nom = db.Column(db.String(100), nullable=False)
    identifiant = db.Column(db.String(50), unique=True, nullable=False)
    telephone = db.Column(db.String(20), nullable=True)
    hash_mot_de_passe = db.Column(db.String(255), nullable=False)

    def get_id(self):
        return f'psychologist_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe, password)

class Recruiter(UserMixin, db.Model):
    __tablename__ = 'recruteurs'
    id = db.Column(db.Integer, primary_key=True)
    id_zone = db.Column(db.Integer, db.ForeignKey('zones.id'), nullable=False)
    nom = db.Column(db.String(100), nullable=False)
    identifiant = db.Column(db.String(50), unique=True, nullable=False)
    telephone = db.Column(db.String(20), nullable=True)
    hash_mot_de_passe = db.Column(db.String(255), nullable=False)

    def get_id(self):
        return f'recruiter_{self.id}'

    def set_password(self, password):
        self.hash_mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.hash_mot_de_passe, password)
