from functools import wraps
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from models.user import UserRole, User


def role_required(role: UserRole):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            current_user_id = get_jwt_identity()

            user = User.objects(id=current_user_id).first()
            if not user or user.role != role:
                return {"msg": "You do not access to this!"}, 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator
