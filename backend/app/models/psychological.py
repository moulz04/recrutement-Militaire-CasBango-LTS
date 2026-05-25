from app.extensions import db
from datetime import datetime

class PsychotechnicalTest(db.Model):
    __tablename__ = 'tests_psychotechniques'
    id = db.Column(db.Integer, primary_key=True)
    id_recrue = db.Column(db.Integer, db.ForeignKey('recrues.id'), nullable=False)
    note = db.Column(db.Float, nullable=False) 
    max_note = db.Column(db.Integer, default=20, nullable=False)
    commentaire = db.Column(db.Text)
    date_test = db.Column(db.DateTime, default=datetime.utcnow)
    nom_psychologue = db.Column(db.String(100))
