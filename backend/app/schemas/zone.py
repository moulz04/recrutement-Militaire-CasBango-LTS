from app.extensions import ma
from app.models.zone import Zone

class ZoneSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Zone
        exclude = ('hash_mot_de_passe_responsable',)
