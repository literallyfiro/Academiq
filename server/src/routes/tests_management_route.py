from typing import Optional

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from decorators import role_required, require_fields
from models.question import create_question
from models.test import *
from models.user import UserRole, User, TestAssignment

tests_bp = Blueprint('tests-management', __name__)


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


def find_question_in_test(test: Test, question_id: str):
    """Find a question in a test by ID"""
    for question in test.questions:
        if str(question.id) == question_id:
            return question
    return None


@tests_bp.route('/', methods=['GET'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def list_tests():
    tests = Test.objects()
    tests_data = [test.to_json() for test in tests]
    return jsonify(
        success=True,
        data=tests_data
    ), 200


@tests_bp.route('/create', methods=['POST'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
@require_fields('title', 'description')
def create_test():
    json_data = request.get_json() or {}

    test = Test(
        title=json_data["title"],
        description=json_data["description"],
        created_by=get_jwt_identity(),
    )
    test.save()

    return jsonify(
        success=True,
        message="Test created successfully",
        data={"title": test.title, "description": test.description}
    ), 201


@tests_bp.route('/<string:test_id>', methods=['GET'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def get_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    return jsonify(
        success=True,
        data=test.to_json()
    ), 200


@tests_bp.route('/<string:test_id>', methods=['PATCH'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def update_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    json_data = request.get_json() or {}

    # Update only allowed fields
    updatable_fields = {'title', 'description', 'settings'}
    for key, value in json_data.items():
        if key in updatable_fields and hasattr(test, key):
            setattr(test, key, value)

    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(
        success=True,
        data=test.to_json()
    ), 200


@tests_bp.route('/<string:test_id>', methods=['DELETE'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def delete_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    test.delete()
    return jsonify(success=True, message="Test deleted successfully"), 200


@tests_bp.route('/<string:test_id>/publish', methods=['POST'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def publish_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    test.status = TestStatus.PUBLISHED
    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Test published successfully", data=test.to_json()), 200


@tests_bp.route('/<string:test_id>/questions', methods=['GET'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def list_questions_in_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    questions_data = [question.to_json() for question in test.questions]
    return jsonify(success=True, data=questions_data), 200


@tests_bp.route('/<string:test_id>/questions', methods=['POST'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
@require_fields('question_type')
def add_question_to_test(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    json_data = request.get_json() or {}
    question_type = json_data.get("question_type")

    try:
        # Iterate over 'json_data' and pass all fields except 'question_type' to create_question
        # Otherwise it will raise an unexpected keyword argument error
        kwargs = {k: v for k, v in json_data.items() if k != "question_type"}
        question = create_question(question_type, **kwargs)
    except ValueError as e:
        return jsonify(success=False, message=str(e)), 400

    test.questions.append(question)
    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Question added to test successfully", data=test.to_json()), 201


@tests_bp.route('/<string:test_id>/questions/<string:question_id>', methods=['PATCH'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def update_question_in_test(test_id, question_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    question = find_question_in_test(test, question_id)
    if not question:
        return jsonify(success=False, message="Question not found in test"), 404

    json_data = request.get_json() or {}

    # Update question fields
    for key, value in json_data.items():
        if hasattr(question, key):
            setattr(question, key, value)

    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Question updated successfully", data=test.to_json()), 200


@tests_bp.route('/<string:test_id>/questions/<string:question_id>', methods=['DELETE'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def remove_question_from_test(test_id, question_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    can_modify, error = check_test_status(test)
    if not can_modify:
        return error

    question = find_question_in_test(test, question_id)
    if not question:
        return jsonify(success=False, message="Question not found in test"), 404

    test.questions.remove(question)
    test.updated_at = datetime.now(timezone.utc)
    test.save()

    return jsonify(success=True, message="Question removed from test successfully", data=test.to_json()), 200


@tests_bp.route('/<string:test_id>/assign', methods=['POST'])
@jwt_required()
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

    if any(str(a.test_id) == str(test.id) for a in user.assigned_tests):
        return jsonify(success=False, message="Test already assigned to user"), 400

    user.update(push__assigned_tests=TestAssignment(test_id=test.id))  # Atomic update

    return jsonify(success=True, message="Test assigned to user successfully"), 200


@tests_bp.route('/<string:test_id>/unassign', methods=['POST'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
@require_fields('user_id')
def unassign_test_from_user(test_id):
    test, error = get_test_or_404(test_id)
    if error:
        return error

    json_data = request.get_json() or {}
    user_id = json_data["user_id"]
    user, error = get_user_or_404(user_id)
    if error:
        return error

    if user.assigned_tests.filter(test_id=test.id).count() == 0:
        return jsonify(success=False, message="Test is not assigned to user"), 400

    user.update(pull__assigned_tests__test_id=test.id)

    return jsonify(success=True, message="Test unassigned from user successfully"), 200
