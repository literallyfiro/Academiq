from flask import Blueprint, jsonify, request
from flask_login import login_required

from decorators import role_required, require_fields
from models.user import User, UserRole, RegistrationRequestStatus
from route_utils import get_user_or_404

reg_bp = Blueprint('admin', __name__)


@reg_bp.route('/users', methods=['GET'])
@login_required
@role_required(UserRole.ADMIN)
def get_all_users():
    users = User.objects()
    users_data = [user.to_dict() for user in users]
    return jsonify(success=True, data=users_data), 200


@reg_bp.route('/users/<string:user_id>', methods=['PATCH'])
@login_required
@role_required(UserRole.ADMIN)
@require_fields('role')
def update_user_role(user_id):
    user, error = get_user_or_404(user_id)
    if error:
        return error

    data = request.get_json()
    new_role = data.get('role')
    if new_role not in UserRole._value2member_map_:
        return jsonify(success=False, message="Invalid role specified"), 400

    user.role = UserRole(new_role)
    user.save()

    return jsonify(success=True, message="User role updated"), 200


@reg_bp.route('/registration-requests', methods=['GET'])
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


@reg_bp.route('/registration-requests/<string:user_id>/approve', methods=['POST'])
@login_required
@role_required(UserRole.ADMIN)
def approve_registration_request(user_id):
    user = User.objects(id=user_id, registration_request_status=RegistrationRequestStatus.PENDING).first()
    if not user:
        return jsonify(success=False, message="Registration request not found"), 404

    user.registration_request_status = RegistrationRequestStatus.APPROVED
    user.save()

    return jsonify(success=True, message="Registration request approved"), 200


@reg_bp.route('/registration-requests/<string:user_id>/reject', methods=['POST'])
@login_required
@role_required(UserRole.ADMIN)
def reject_registration_request(user_id):
    user = User.objects(id=user_id, registration_request_status=RegistrationRequestStatus.PENDING).first()
    if not user:
        return jsonify(success=False, message="Registration request not found"), 404

    user.registration_request_status = RegistrationRequestStatus.REJECTED
    user.save()

    return jsonify(success=True, message="Registration request rejected"), 200
