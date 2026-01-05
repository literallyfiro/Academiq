from datetime import timezone
from typing import Optional

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user

from decorators import role_required, require_fields
from models.test import *
from models.user import UserRole, User, TestAssignment
from route_utils import get_test_or_404

tests_bp = Blueprint('tests-management', __name__)


def get_user_by_email_or_404(user_email: str) -> tuple[Optional[User], Optional[tuple]]:
    """Get user by Email or return 404 error response"""
    user = User.objects(email=user_email).first()
    if not user:
        return None, (jsonify(success=False, message="User not found"), 404)
    return user, None


def check_test_status(test: Test) -> tuple[bool, Optional[tuple]]:
    """Check if the test is published"""
    if test.status == TestStatus.PUBLISHED:
        return False, (jsonify(success=False, message="Cannot modify a published test"), 400)
    return True, None


@tests_bp.route('/', methods=['GET'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def list_tests():
    tests = Test.objects()
    tests_data = [test.to_dict() for test in tests]
    return jsonify(
        success=True,
        data=tests_data
    ), 200


@tests_bp.route('/create', methods=['POST'])
@login_required
@role_required(UserRole.TEST_MANAGER)
@require_fields('title', 'description')
def create_test():
    json_data = request.get_json() or {}

    existing = Test.objects(title=json_data["title"]).first()
    if existing:
        return jsonify(success=False, message="Test with this title already exists"), 400

    test = Test(
        title=json_data["title"],
        description=json_data["description"],
        created_by=current_user.id
    )

    test.question = Question()
    test.save()

    return jsonify(
        success=True,
        message="Test created successfully",
        data={"id": str(test.id)}
    ), 201


@tests_bp.route('/<string:test_id>', methods=['GET'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def get_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    return jsonify(
        success=True,
        data=test.to_dict()
    ), 200


@tests_bp.route('/<string:test_id>', methods=['DELETE'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def delete_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    # For every assigned user, remove the test assignment
    assigned_users = User.objects(assigned_tests__test=test)
    for user in assigned_users:
        user.update(pull__assigned_tests__test=test)

    test.delete()
    return jsonify(success=True, message="Test deleted successfully"), 200


@tests_bp.route('/<string:test_id>/publish', methods=['POST'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def publish_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    question = test.question
    if not question or not question.text:
        return jsonify(success=False, message="Cannot publish test without a valid question"), 400

    test.status = TestStatus.PUBLISHED
    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Test published successfully", data=test.to_json()), 200


@tests_bp.route('/<string:test_id>/question', methods=['PATCH'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def update_question_in_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    question = test.question
    json_data = request.get_json() or {}

    if not question.text:
        question_text = json_data.get("text", "")
        if not question_text:
            return jsonify(success=False, message="Question text is required to create a new question"), 400
        question.text = question_text

    # Update question fields
    for key, value in json_data.items():
        if hasattr(question, key):
            setattr(question, key, value)

    test.total_time_seconds = json_data.get("total_time_seconds", test.total_time_seconds)

    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Question updated successfully", data=test.to_json()), 200


@tests_bp.route('/<string:test_id>/assign', methods=['POST'])
@login_required
@role_required(UserRole.TEST_MANAGER)
@require_fields('user_email')
def assign_test_to_user(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    json_data = request.get_json() or {}
    user_email = json_data["user_email"]
    user, error = get_user_by_email_or_404(user_email)
    if error:
        return error

    if any(str(a.test.id) == str(test.id) for a in user.assigned_tests):
        return jsonify(success=False, message="Test already assigned to user"), 400

    user.update(push__assigned_tests=TestAssignment(test=test))

    return jsonify(success=True, message="Test assigned to user successfully"), 200


@tests_bp.route('/<string:test_id>/unassign', methods=['POST'])
@login_required
@role_required(UserRole.TEST_MANAGER)
@require_fields('user_email')
def unassign_test_from_user(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    json_data = request.get_json() or {}
    user_email = json_data["user_email"]
    user, error = get_user_by_email_or_404(user_email)
    if error:
        return error

    if all(str(a.test.id) != str(test.id) for a in user.assigned_tests):
        return jsonify(success=False, message="Test is not assigned to user"), 400

    for assignment in user.assigned_tests:
        if assignment.attempt is not None and str(assignment.test.id) == str(test.id):
            return jsonify(success=False, message="Cannot unassign test with active attempts"), 400

    user.update(pull__assigned_tests__test=test)

    return jsonify(success=True, message="Test unassigned from user successfully"), 200


@tests_bp.route('/<string:test_id>/assigned-users', methods=['GET'])
@login_required
@role_required(UserRole.TEST_MANAGER)
def list_assigned_users(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    # assigned_users = User.objects(assigned_tests__test_id=test.id)
    assigned_users = User.objects(assigned_tests__test=test)
    users_data = [
        {
            "id": str(user.id),
            "email": user.email,
            "username": user.username
        }
        for user in assigned_users
    ]

    return jsonify(
        success=True,
        data=users_data
    ), 200
