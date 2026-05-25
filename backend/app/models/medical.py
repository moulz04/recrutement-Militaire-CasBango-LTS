from app.extensions import db

class MedicalInfo(db.Model):
    __tablename__ = 'informations_medicales'
    id = db.Column(db.Integer, primary_key=True)
    id_recrue = db.Column(db.Integer, db.ForeignKey('recrues.id'), nullable=False)
    date_visite = db.Column(db.Date)
    date_decision = db.Column(db.Date)
    motif_inaptitude = db.Column(db.Text)
    nom_medecin = db.Column(db.String(100))
