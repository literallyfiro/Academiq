from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, create_access_token, get_jwt

from datetime import datetime, timezone, timedelta
from bson.objectid import ObjectId

from decorators import attempt_token_required, require_fields
from models.question import GradingMode
from models.test import Test, TestStatus, TestSettings
from models.test_assignment import TestAttempt, TestAttemptStatus, TestAnswer, AnswerGrading
from redis_client import redis_client
from commands.grading_command import AutoGradeCommand
from route_utils import get_user_or_404

test_attempt_bp = Blueprint('test_attempts', __name__)


def convert_attempt_to_embedded(redis_data: dict, assignment_id: str, attempt_number: int) -> TestAttempt:
    """Convert Redis attempt data to MongoDB TestAttempt embedded document"""

    end_time_str = redis_data.get('end_time')
    end_time = datetime.fromisoformat(end_time_str).replace(tzinfo=timezone.utc) if end_time_str else None

    attempt = TestAttempt(
        attempt_id=ObjectId(redis_data['attempt_id']),
        assignment_id=ObjectId(assignment_id),
        attempt_number=attempt_number,
        start_time=datetime.fromisoformat(redis_data['start_time']).replace(tzinfo=timezone.utc),
        end_time=end_time,
        status=TestAttemptStatus(redis_data['status']),
        tab_switch_count=redis_data.get('tab_switch_count', 0),
        answers=[],
        total_score=redis_data.get('total_score', 0.0),
        overall_feedback=redis_data.get('overall_feedback', '')
    )

    # Convert answers
    for ans_data in redis_data.get('answers', []):
        answer = TestAnswer(
            question_id=ans_data['question_id'],
            response_data=ans_data['response_data']
        )
        if 'grading' in ans_data:
            grading = ans_data['grading']
            answer.grading = AnswerGrading(
                is_graded=grading.get('is_graded', False),
                is_correct=grading.get('is_correct', False),
                score=grading.get('score', 0.0),
                feedback=grading.get('feedback', '')
            )
        attempt.answers.append(answer)

    return attempt


@test_attempt_bp.route('/attempts/<string:assignment_id>', methods=['POST'])
@jwt_required()
def start_test_attempt(assignment_id: str):
    user_id = get_jwt_identity()
    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Test assignment not found"), 404

    test = Test.objects(id=assignment.test_id, status=TestStatus.PUBLISHED).first()
    if not test:
        return jsonify(success=False, message="Test not found or not published"), 404

    active_attempt = redis_client.get_active_attempt(user_id)
    if active_attempt:
        return jsonify(
            success=False,
            message="An active test attempt session already exists",
            data={"attempt_id": active_attempt['attempt_id']}
        ), 400

    settings: TestSettings = test.settings
    now = datetime.now(timezone.utc)

    if len(assignment.attempts_made) >= settings.max_attempts:
        return jsonify(success=False, message="Maximum number of attempts reached"), 400

    # Calculate expiration time
    if settings.total_time_seconds > 0:
        delta = timedelta(seconds=settings.total_time_seconds)
    elif assignment.due_date:
        delta = assignment.due_date - now
    else:
        delta = timedelta(days=1)

    ttl_seconds = int(delta.total_seconds())

    if ttl_seconds <= 0:
        return jsonify(success=False, message="Test assignment is past due date or expiration time is zero."), 400

    new_attempt_id = str(ObjectId())

    attempt_data = {
        'attempt_id': new_attempt_id,
        'user_id': str(user_id),
        'assignment_id': assignment_id,
        'test_id': str(test.id),
        'attempt_number': len(assignment.attempts_made) + 1,
        'start_time': now.isoformat(),
        'status': TestAttemptStatus.IN_PROGRESS.value,
        'questions': [q.to_dict() for q in test.questions],
        'answers': []
    }

    redis_client.save_attempt(new_attempt_id, attempt_data, ttl=ttl_seconds)

    token = create_access_token(
        identity=str(user_id),
        expires_delta=delta,
        additional_claims={
            "token_type": "attempt_session",
            "assignment_id": assignment_id,
            "attempt_id": new_attempt_id
        }
    )

    return jsonify(
        success=True,
        message="Test attempt session created successfully",
        data={
            "attempt_token": token,
            "attempt_id": new_attempt_id,
            "expires_in": ttl_seconds
        }
    ), 200


@test_attempt_bp.route('/attempts/<string:assignment_id>/answer', methods=['POST'])
@require_fields('question_id', 'response_data')
@jwt_required()
@attempt_token_required()
def submit_single_answer(assignment_id: str):
    user_id = get_jwt_identity()
    data = request.get_json()
    question_id = data.get('question_id')
    response_data = data.get('response_data')

    claims = get_jwt()
    attempt_id = claims.get("attempt_id")
    token_assignment_id = claims.get("assignment_id")
    if token_assignment_id != assignment_id:
        return jsonify(success=False, message="Assignment ID mismatch between URL and session token."), 400

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found or expired"), 404

    if attempt.get('user_id') != user_id:
        return jsonify(success=False, message="Attempt does not belong to the current user."), 403

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Test is not in progress"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    test = Test.objects(id=assignment.test_id).first()
    question_def = test.find_question(question_id=question_id)

    if not question_def:
        return jsonify(success=False, message="Question not found in test"), 404

    if not redis_client.save_answer(attempt_id, question_id, response_data):
        return jsonify(success=False,
                       message="Failed to save answer, attempt may have expired or data integrity issue."), 500

    return jsonify(success=True, message="Answer saved"), 200


@test_attempt_bp.route('/attempts/<string:attempt_id>/submit', methods=['POST'])
@jwt_required()
@attempt_token_required()
def submit_test(attempt_id: str):
    user_id = get_jwt_identity()
    claims = get_jwt()
    token_attempt_id = claims.get("attempt_id")
    token_assignment_id = claims.get("assignment_id")

    if token_attempt_id != attempt_id:
        return jsonify(success=False, message="Attempt ID mismatch between URL and session token."), 400

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found or expired"), 404

    if attempt.get('user_id') != user_id:
        return jsonify(success=False, message="You do not have permission to submit this attempt."), 403

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Attempt already finalized"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=token_assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    test = Test.objects(id=assignment.test_id).first()

    total_score = 0.0
    requires_manual_review = False
    graded_answers = []

    for ans_data in attempt.get('answers', []):
        question_id = ans_data['question_id']
        q_def = test.find_question(question_id=question_id)

        if not q_def:
            continue

        answer = TestAnswer(
            question_id=ans_data['question_id'],
            response_data=ans_data['response_data']
        )

        if q_def.grading_mode == GradingMode.MANUAL:
            requires_manual_review = True
            answer.grading.is_graded = False
        else:
            # Auto-grading
            if q_def.supports_auto_grading():
                command = AutoGradeCommand(q_def, answer)
                command.execute()
                total_score += answer.grading.score
            else:
                # Question type exists, but doesn't support auto-grading
                requires_manual_review = True
                answer.grading.is_graded = False

        graded_answers.append(answer)

    attempt['end_time'] = datetime.now(timezone.utc).isoformat()
    attempt['total_score'] = total_score

    if requires_manual_review:
        attempt['status'] = TestAttemptStatus.IN_REVIEW.value
    else:
        attempt['status'] = TestAttemptStatus.GRADED.value

    attempt['answers'] = [
        {
            'question_id': ans.question_id,
            'response_data': ans.response_data,
            'grading': {
                'is_graded': ans.grading.is_graded,
                'is_correct': ans.grading.is_correct,
                'score': ans.grading.score,
                'feedback': ans.grading.feedback or ''
            }
        }
        for ans in graded_answers
    ]

    redis_client.save_attempt(attempt_id, attempt)

    try:
        attempt_number = attempt.get('attempt_number')
        test_attempt = convert_attempt_to_embedded(
            attempt,
            token_assignment_id,
            attempt_number
        )
        assignment.attempts_made.append(test_attempt)
        user.save()

        redis_client.delete_attempt(attempt_id)

    except Exception as e:
        print(f"Error saving test attempt to database: {e}")
        return jsonify(success=False,
                       message="Test submission failed on database save (persistence error). Contact support."), 500

    return jsonify(
        success=True,
        message="Test submitted successfully",
        data={
            "status": test_attempt.status.value,
            "requires_manual_review": requires_manual_review
        }
    ), 200


@test_attempt_bp.route('/attempts/abandon', methods=['POST'])
@jwt_required()
def abandon_active_test():
    user_id = get_jwt_identity()

    attempt = redis_client.get_active_attempt(user_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Cannot abandon finished test"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment_id = attempt['assignment_id']
    attempt_id = attempt['attempt_id']

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    attempt['status'] = TestAttemptStatus.ABANDONED.value
    attempt['end_time'] = datetime.now(timezone.utc).isoformat()
    # No need to save to redis here, as we immediately save to MongoDB below

    try:
        attempt_number = attempt.get('attempt_number')
        test_attempt = convert_attempt_to_embedded(attempt, assignment_id, attempt_number)
        assignment.attempts_made.append(test_attempt)
        user.save()

        redis_client.delete_attempt(attempt_id)
    except Exception as e:
        print(f"Error finalizing abandonment: {e}")
        return jsonify(success=False, message="Failed to finalize abandonment due to persistence error."), 500

    return jsonify(success=True, message="Test abandoned"), 200


@test_attempt_bp.route('/attempts/current', methods=['GET'])
@jwt_required()
def get_current_attempt():
    attempt = redis_client.get_active_attempt(get_jwt_identity())
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    response_data = {k: v for k, v in attempt.items() if k != 'questions'}

    return jsonify(success=True, data=response_data), 200
