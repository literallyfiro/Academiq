from flask import Blueprint, jsonify
from flask_login import login_required

#from flask_jwt_extended import jwt_required

from decorators import role_required
from models.user import User, UserRole, RegistrationRequestStatus

reg_bp = Blueprint('registration-requests', __name__)


@reg_bp.route('/', methods=['GET'])
@login_required
@role_required(UserRole.ADMIN)
def get_registration_requests():
    pending_requests = User.objects(registration_request_status=RegistrationRequestStatus.PENDING)
    requests_data = [
        {
            'id': str(req.id),
            'username': req.username,
            'email': req.email,
            'created_at': req.created_at.isoformat()
        }
        for req in pending_requests
    ]

    return jsonify(success=True, data=requests_data), 200


@reg_bp.route('/<string:user_id>/approve', methods=['POST'])
#@jwt_required()
@role_required(UserRole.ADMIN)
def approve_registration_request(user_id):
    user = User.objects(id=user_id, registration_request_status=RegistrationRequestStatus.PENDING).first()
    if not user:
        return jsonify(success=False, message="Registration request not found"), 404

    user.registration_request_status = RegistrationRequestStatus.APPROVED
    user.save()

    return jsonify(success=True, message="Registration request approved"), 200


@reg_bp.route('/<string:user_id>/reject', methods=['POST'])
#@jwt_required()
@role_required(UserRole.ADMIN)
def reject_registration_request(user_id):
    user = User.objects(id=user_id, registration_request_status=RegistrationRequestStatus.PENDING).first()
    if not user:
        return jsonify(success=False, message="Registration request not found"), 404

    user.registration_request_status = RegistrationRequestStatus.REJECTED
    user.save()

    return jsonify(success=True, message="Registration request rejected"), 200
