from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity, get_jwt
from models.user import UserRole, User


def role_required(role: UserRole):
    """
    Decorator to enforce role-based access control on Flask routes.

    :param role: The required UserRole to access the route.
    :return: Decorated function that checks user role before proceeding.

    Usage:
        @app.route('/admin')
        @jwt_required()
        @role_required(UserRole.ADMIN)
        def admin_route():
            ...
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            current_user_id = get_jwt_identity()

            user = User.objects(id=current_user_id).first()
            if not user:
                return {"msg": "User not found"}, 404

            if user.role == UserRole.ADMIN:
                return fn(*args, **kwargs)

            if user.role != role:
                return {"msg": "You do not access to this!"}, 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_fields(*required_fields: str):
    """
    Decorator to validate required fields in JSON request body.

    :param required_fields: Fields that must be present in the JSON body.
    :return: Decorated function that checks for required fields before proceeding.

    Usage:
        @require_fields('title', 'description')
        def create_test():
            json_data = request.get_json()
            # json_data is guaranteed to have 'title' and 'description'
            ...
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            json_data = request.get_json() or {}

            missing = [field for field in required_fields if field not in json_data]
            if missing:
                return jsonify(
                    success=False,
                    message=f"Missing required fields: {', '.join(missing)}"
                ), 400

            return func(*args, **kwargs)

        return wrapper

    return decorator


def attempt_token_required():
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            if claims.get("token_type") != "attempt_session":
                return jsonify(success=False, message="Invalid token type for this endpoint"), 403
            return func(*args, **kwargs)

        return wrapper

    return decorator
