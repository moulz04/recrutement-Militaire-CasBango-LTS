from flask import Blueprint, jsonify, request
from app.services.recruit_service import RecruitService
from app.schemas.recruit import RecruitSchema

recruits_bp = Blueprint('recruits_api', __name__)
recruit_schema = RecruitSchema()
recruits_schema = RecruitSchema(many=True)

@recruits_bp.route('/', methods=['GET'])
def get_recruits():
    recruits = RecruitService.get_all_recruits()
    return jsonify(recruits_schema.dump(recruits))

@recruits_bp.route('/<int:id>', methods=['GET'])
def get_recruit(id):
    recruit = RecruitService.get_recruit_by_id(id)
    if not recruit:
        return jsonify({"message": "Recruit not found"}), 404
    return jsonify(recruit_schema.dump(recruit))

@recruits_bp.route('/', methods=['POST'])
def create_recruit():
    data = request.get_json()
    recruit = RecruitService.create_recruit(data)
    return jsonify(recruit_schema.dump(recruit)), 201
