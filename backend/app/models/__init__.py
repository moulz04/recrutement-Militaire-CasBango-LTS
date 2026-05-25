from app.models.users import Manager, SuperAdmin, Doctor, Psychologist, Recruiter
from app.models.zone import Zone
from app.models.recruit import Recruit, Diploma, Speciality
from app.models.medical import MedicalInfo
from app.models.psychological import PsychotechnicalTest

__all__ = [
    'Manager', 'SuperAdmin', 'Doctor', 'Psychologist', 'Recruiter',
    'Zone', 'Recruit', 'Diploma', 'Speciality', 'MedicalInfo', 'PsychotechnicalTest'
]
