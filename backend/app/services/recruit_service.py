from app.repositories.recruit_repository import RecruitRepository
from app.models.recruit import Recruit

class RecruitService:
    @staticmethod
    def get_all_recruits():
        return RecruitRepository.get_all()

    @staticmethod
    def get_recruit_by_id(recruit_id):
        return RecruitRepository.get_by_id(recruit_id)

    @staticmethod
    def create_recruit(data):
        recruit = Recruit(**data)
        return RecruitRepository.save(recruit)

    @staticmethod
    def get_recruits_by_zone(zone_id):
        return RecruitRepository.get_by_zone(zone_id)
