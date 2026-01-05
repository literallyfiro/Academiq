from functools import wraps

from flask import jsonify, request
from flask_login import current_user

from models.user import UserRole


def role_required(role: UserRole):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_user is None:
                return jsonify(success=False, message="Authentication required"), 401

            if current_user.role == UserRole.ADMIN:
                return fn(*args, **kwargs)

            if current_user.role != role:
                return jsonify(success=False, message="Insufficient permissions"), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_fields(*required_fields: str):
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
