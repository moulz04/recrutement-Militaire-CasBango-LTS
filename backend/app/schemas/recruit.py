from app.extensions import ma
from app.models.recruit import Recruit, Diploma, Speciality
from marshmallow import fields

class DiplomaSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Diploma

class SpecialitySchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Speciality

class RecruitSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Recruit
        include_fk = True
    
    age = fields.Int(dump_only=True)
    diplome = fields.Nested(DiplomaSchema, dump_only=True)
    specialite = fields.Nested(SpecialitySchema, attribute="specialite_rel", dump_only=True)
