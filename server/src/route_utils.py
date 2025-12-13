from typing import Optional

from flask import jsonify

from models.test import Test
from models.user import User


def get_test_or_404(test_id: str) -> tuple[Optional[Test], Optional[tuple]]:
    """Get test by ID or return 404 error response"""
    test = Test.objects(id=test_id).first()
    if not test:
        return None, (jsonify(success=False, message="Test not found"), 404)
    return test, None


def get_user_or_404(user_id: str) -> tuple[Optional[User], Optional[tuple]]:
    """Get user by ID or return 404 error response"""
    user = User.objects(id=user_id).first()
    if not user:
        return None, (jsonify(success=False, message="User not found"), 404)
    return user, None



