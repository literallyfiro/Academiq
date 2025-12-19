from datetime import datetime, timezone, timedelta
import logging
import flask_login
from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_login import login_required

from decorators import require_fields
from models.test import Test, TestStatus, TestSettings
from models.test_assignment import TestAttempt, TestAttemptStatus, TestAnswer
from redis_client import redis_client

test_attempt_bp = Blueprint('test-attempts', __name__)

logger = logging.getLogger(__name__)


def convert_attempt_to_embedded(redis_data: dict, assignment_id: str) -> TestAttempt:
    """Convert Redis attempt data to MongoDB TestAttempt embedded document"""

    end_time_str = redis_data.get('end_time')
    end_time = datetime.fromisoformat(end_time_str).replace(tzinfo=timezone.utc) if end_time_str else None
    code_submitted = redis_data.get('code_submitted')

    answer = None
    if code_submitted:
        answer = TestAnswer(code_submitted=code_submitted)

    attempt = TestAttempt(
        attempt_id=ObjectId(redis_data['attempt_id']),
        assignment_id=ObjectId(assignment_id),
        start_time=datetime.fromisoformat(redis_data['start_time']).replace(tzinfo=timezone.utc),
        end_time=end_time,
        status=TestAttemptStatus(redis_data['status']),
        answer=answer
    )
    return attempt


@test_attempt_bp.route('/attempts/<string:assignment_id>', methods=['POST'])
@login_required
def start_test_attempt(assignment_id: str):
    user = flask_login.current_user

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Test assignment not found"), 404

    test = Test.objects(id=assignment.test_id, status=TestStatus.PUBLISHED).first()
    if not test:
        return jsonify(success=False, message="Test not found or not published"), 404

    active_attempt = redis_client.get_active_attempt(str(user.id))
    if active_attempt:
        return jsonify(
            success=False,
            message="An active test attempt session already exists",
            data={"attempt_id": active_attempt['attempt_id']}
        ), 400

    settings: TestSettings = test.settings
    now = datetime.now(timezone.utc)

    if assignment.attempt is not None:
        return jsonify(success=False, message="Test assignment has already been attempted"), 400

    delta = timedelta(seconds=settings.total_time_seconds)
    ttl_seconds = int(delta.total_seconds())

    if ttl_seconds <= 0:
        return jsonify(success=False, message="expiration time is zero."), 400

    new_attempt_id = str(ObjectId())

    attempt_data = {
        'attempt_id': new_attempt_id,
        'user_id': str(user.id),
        'assignment_id': assignment_id,
        'test_id': str(test.id),
        'start_time': now.isoformat(),
        'expires_at': (now + delta).isoformat(),
        'code_submitted': None
    }

    redis_client.save_attempt(new_attempt_id, attempt_data, ttl=ttl_seconds)

    return jsonify(
        success=True,
        message="Test attempt session created successfully",
        data={
            # "attempt_token": token,
            "attempt_id": new_attempt_id,
            "expires_in": ttl_seconds,
            "test": test.to_dict()
        }
    ), 200


@test_attempt_bp.route('/attempts/<string:attempt_id>/submit', methods=['POST'])
@require_fields('code_submitted')
@login_required
def submit_answer(attempt_id: str):
    user = flask_login.current_user
    data = request.get_json() or {}

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found or expired"), 404

    if attempt.get('user_id') != str(user.id):
        return jsonify(success=False, message="Attempt does not belong to the current user."), 403

    assignment_id = attempt.get('assignment_id')
    assignment = user.get_assigned_test(assignment_id=assignment_id)

    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    code_submitted = data['code_submitted']

    attempt['end_time'] = datetime.now(timezone.utc).isoformat()
    attempt['status'] = TestAttemptStatus.IN_REVIEW.value
    attempt['code_submitted'] = code_submitted

    try:
        test_attempt = convert_attempt_to_embedded(attempt, assignment_id)
        assignment.attempt = test_attempt
        #assignment.attempt.answer.validation_result = None
        user.save()

        redis_client.delete_attempt(attempt_id)
    except Exception as e:
        logger.error(f"Error saving test attempt to database: {e}")
        return jsonify(success=False,
                       message="Test submission failed on database save (persistence error). Contact support."), 500

    return jsonify(success=True, message="Answer submitted successfully",
                   data={"attempt_id": str(test_attempt.attempt_id)}), 200


@test_attempt_bp.route('/attempts/<string:attempt_id>/abandon', methods=['POST'])
@login_required
def abandon_active_test(attempt_id: str):
    user = flask_login.current_user

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found or expired"), 404

    if attempt.get('user_id') != str(user.id):
        return jsonify(success=False, message="Attempt does not belong to the current user."), 403

    assignment_id = attempt.get('assignment_id')
    assignment = user.get_assigned_test(assignment_id=assignment_id)

    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    attempt['status'] = TestAttemptStatus.ABANDONED.value
    attempt['end_time'] = datetime.now(timezone.utc).isoformat()

    try:
        test_attempt = convert_attempt_to_embedded(attempt, assignment_id)
        assignment.attempt = test_attempt
        user.save()

        redis_client.delete_attempt(attempt_id)
    except Exception as e:
        logger.error(f"Error saving test attempt to database: {e}")
        return jsonify(success=False,
                       message="Test submission failed on database save (persistence error). Contact support."), 500

    return jsonify(success=True, message="Test abandoned successfully"), 200


@test_attempt_bp.route('/attempts/<string:attempt_id>/save-progress', methods=['POST'])
@login_required
def save_progress(attempt_id: str):
    user = flask_login.current_user
    data = request.get_json()

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found or expired"), 404

    if attempt.get('user_id') != str(user.id):
        return jsonify(success=False, message="Attempt does not belong to the current user."), 403

    # Update code in Redis
    code = data.get('code_submitted', '')
    attempt['code_submitted'] = code

    redis_client.save_attempt(attempt_id, attempt)

    return jsonify(success=True, message="Progress saved"), 200
