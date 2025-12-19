from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt
from flask_login import current_user

from models.user import UserRole


def role_required(role: UserRole):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_user is None:
                return {"msg": "Authentication required!"}, 401

            if current_user.role == UserRole.ADMIN:
                return fn(*args, **kwargs)

            if current_user.role != role:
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
