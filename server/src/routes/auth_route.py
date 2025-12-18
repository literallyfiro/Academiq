from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from models.user import User

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    current_user = get_jwt_identity()

    user = User.objects(id=current_user).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    return jsonify(
        success=True,
        data=user.to_dict()
    ), 200
