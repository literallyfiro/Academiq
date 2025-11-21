from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, create_refresh_token, get_jwt_identity, jwt_required

from models.user import User, RegistrationRequestStatus
from password import hash_password, check_password

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register():
    json_data = request.get_json() or {}

    fields = ["username", "email", "password"]
    if not all(field in json_data for field in fields):
        return jsonify(success=False, message="Missing username, email, or password"), 400

    username = json_data.get("username")
    email = json_data.get("email")
    password = json_data.get("password")

    if User.objects(email=email).first() or User.objects(username=username).first():
        return jsonify(success=False, message="Email or username already registered"), 409

    password_hash = hash_password(password)
    registration = User(
        email=email,
        username=username,
        password_hash=password_hash
    )
    registration.save()

    return jsonify(
        success=True,
        message="Registration request submitted successfully",
        data={"username": username, "email": email}
    ), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    json_data = request.get_json() or {}

    fields = ["email", "password"]
    if not all(field in json_data for field in fields):
        return jsonify(success=False, message="Missing email or password"), 400

    email = json_data.get("email")
    password = json_data.get("password")

    user = User.objects(email=email).first()
    if not user:
        return jsonify(success=False, message="Invalid credentials"), 401

    if not check_password(password, user.password_hash):
        return jsonify(success=False, message="Invalid credentials"), 401

    if user.registration_request_status == RegistrationRequestStatus.PENDING.value:
        return jsonify(success=False, message="Registration request is still pending approval"), 403

    if user.registration_request_status == RegistrationRequestStatus.REJECTED.value:
        return jsonify(success=False, message="Registration request has been rejected"), 403

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify(
        success=True,
        message="Login successful",
        data={
            "access_token": access_token,
            "refresh_token": refresh_token
        }
    ), 200


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    current_user = get_jwt_identity()

    user = User.objects(id=current_user).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    return jsonify(
        success=True,
        data=user.to_json()
    ), 200
