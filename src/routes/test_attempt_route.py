from concurrent.futures import ThreadPoolExecutor

from datetime import datetime, timezone, timedelta
import logging
import flask_login
from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required

from decorators import require_fields
from models.question import ValidationResult
from models.test import Test, TestStatus
from models.test_assignment import TestAttempt, TestAttemptStatus, TestAnswer
from models.user import User
from redis_client import redis_client

test_attempt_bp = Blueprint('test-attempts', __name__)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

executor = ThreadPoolExecutor(max_workers=4)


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

    test = assignment.test
    if test.status != TestStatus.PUBLISHED:
        return jsonify(success=False, message="Test not found or not published"), 404

    active_attempt = redis_client.get_active_attempt(str(user.id))
    if active_attempt:
        return jsonify(
            success=False,
            message="An active test attempt session already exists",
            data={"attempt_id": active_attempt['attempt_id']}
        ), 400

    if assignment.attempt is not None:
        return jsonify(success=False, message="Test assignment has already been attempted"), 400

    now = datetime.now(timezone.utc)
    delta = timedelta(seconds=test.total_time_seconds)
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

    redis_client.save_attempt(new_attempt_id, attempt_data)

    return jsonify(
        success=True,
        message="Test attempt session created successfully",
        data={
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
        assignment.attempt.status = TestAttemptStatus.IN_REVIEW
        user.save()

        # Submit validation to background thread
        executor.submit(
            validate_and_grade_attempt,
            current_app.app_context(),
            str(user.id),
            assignment_id,
            attempt_id,
            code_submitted
        )

        redis_client.delete_attempt(attempt_id)
    except Exception as e:
        logger.error(f"Error saving test attempt to database: {e}")
        return jsonify(success=False,
                       message="Test submission failed on database save (persistence error). Contact support."), 500

    return jsonify(success=True, message="Answer submitted successfully",
                   data={"attempt_id": str(test_attempt.attempt_id)}), 200


def validate_and_grade_attempt(app_context, user_id: str, assignment_id: str, attempt_id: str, code_submitted: str):
    """Background task to validate and grade the attempt"""
    app_context.push()
    try:
        user = User.objects(id=user_id).first()
        if not user:
            logger.error(f"User {user_id} not found in background validation")
            return

        assignment = user.get_assigned_test(assignment_id=assignment_id)
        if not assignment:
            logger.error(f"Assignment {assignment_id} not found in background validation")
            return

        logger.info(f"Starting code validation for attempt {attempt_id}: code submitted: {code_submitted}")

        try:
            val = assignment.test.question.validate_answer(code_submitted, attempt_id)
            logger.info(f"Code validation result for attempt {attempt_id}: {val.to_dict()}")

            assignment.attempt.answer.validation_result = val
            assignment.attempt.status = TestAttemptStatus.GRADED
            user.save()
        except Exception as e:
            assignment.attempt.status = TestAttemptStatus.INTERNAL_ERROR
            user.save()
            logger.error(f"Error during code validation for attempt {attempt_id}: {e}", exc_info=True)

    except Exception as e:
        logger.error(f"Error in background validation for attempt {attempt_id}: {e}", exc_info=True)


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
