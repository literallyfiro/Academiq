from flask import Blueprint, jsonify
from flask_login import login_required, current_user

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/me', methods=['GET'])
@login_required
def me():
    return jsonify(
        success=True,
        data=current_user.to_dict()
    ), 200
