from app.repositories.base_repository import BaseRepository
from app.models.recruit import Recruit

class RecruitRepository(BaseRepository):
    model = Recruit

    @classmethod
    def get_by_zone(cls, zone_id):
        return cls.model.query.filter_by(id_zone=zone_id).all()
