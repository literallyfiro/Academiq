from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, create_access_token, get_jwt

from decorators import attempt_token_required, require_fields
from models.question import GradingMode
from models.test import *
from redis_client import redis_client
from commands.grading_command import AutoGradeCommand
from route_utils import get_user_or_404

test_attempt_bp = Blueprint('test_attempts', __name__)


def convert_attempt_to_embedded(redis_data: dict, assignment_id: str, attempt_number: int) -> TestAttempt:
    """Convert Redis attempt data to MongoDB TestAttempt embedded document"""
    attempt = TestAttempt(
        attempt_id=ObjectId(redis_data['attempt_id']),
        assignment_id=assignment_id,
        attempt_number=attempt_number,
        start_time=datetime.fromisoformat(redis_data['start_time']),
        end_time=datetime.fromisoformat(redis_data['end_time']) if redis_data.get('end_time') else None,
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

    # Check if already an active attempt
    for attempt in assignment.attempts_made:
        if attempt.status == TestAttemptStatus.IN_PROGRESS:
            return jsonify(success=False, message="An active test attempt is already in progress"), 400

    settings: TestSettings = test.settings

    # Check attempt limit
    if len(assignment.attempts_made) >= settings.max_attempts:
        return jsonify(success=False, message="Maximum number of attempts reached"), 400

    # Check due date
    if assignment.due_date and assignment.due_date < datetime.now(timezone.utc):
        return jsonify(success=False, message="Test assignment is past due date"), 400

    now = datetime.now(timezone.utc)

    # Calculate expiration time
    if settings.total_time_seconds > 0:
        from datetime import timedelta
        delta = timedelta(seconds=settings.total_time_seconds)
    else:
        # Use due date or default to 24 hours
        if assignment.due_date:
            delta = assignment.due_date - now
        else:
            from datetime import timedelta
            delta = timedelta(hours=24)

    new_attempt_id = str(ObjectId())

    attempt_data = {
        'attempt_id': new_attempt_id,
        'user_id': str(user_id),
        'assignment_id': assignment_id,
        'test_id': str(test.id),
        'attempt_number': len(assignment.attempts_made) + 1,
        'start_time': now.isoformat(),
        'status': TestAttemptStatus.IN_PROGRESS.value,
        'tab_switch_count': 0,
        'answers': []
    }

    redis_client.save_attempt(new_attempt_id, attempt_data, ttl=int(delta.total_seconds()))

    # Create JWT token for attempt session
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
            "expires_in": delta.total_seconds()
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

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Test is not in progress"), 400

    # Verify assignment belongs to user
    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    # Validate question exists in test
    test = Test.objects(id=assignment.test_id).first()
    question_def = test.find_question(question_id=question_id)

    if not question_def:
        return jsonify(success=False, message="Question not found in test"), 404

    redis_client.save_answer(attempt_id, question_id, response_data)

    return jsonify(success=True, message="Answer saved"), 200


@test_attempt_bp.route('/attempts/<string:assignment_id>/submit', methods=['POST'])
@jwt_required()
@attempt_token_required()
def submit_test(assignment_id: str):
    user_id = get_jwt_identity()
    claims = get_jwt()
    attempt_id = claims.get("attempt_id")

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Attempt already finalized"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    test = Test.objects(id=assignment.test_id).first()

    total_score = 0.0
    requires_manual_review = False

    # Process answers with grading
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
            if q_def.supports_auto_grading():
                command = AutoGradeCommand(q_def, answer)
                command.execute()
                total_score += answer.grading.score
            else:
                requires_manual_review = True
                answer.grading.is_graded = False

        graded_answers.append(answer)

    # Update Redis attempt status
    attempt['end_time'] = datetime.now(timezone.utc).isoformat()
    attempt['total_score'] = total_score

    if requires_manual_review:
        attempt['status'] = TestAttemptStatus.IN_REVIEW.value
    else:
        attempt['status'] = TestAttemptStatus.GRADED.value

    # Convert answers to dicts for Redis storage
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

    test_attempt = convert_attempt_to_embedded(attempt, assignment_id, len(assignment.attempts_made) + 1)
    assignment.attempts_made.append(test_attempt)
    user.save()

    redis_client.delete_attempt(attempt_id)

    return jsonify(
        success=True,
        message="Test submitted successfully",
        data={
            "status": test_attempt.status.value,
            "final_score": total_score if not requires_manual_review else None,
            "requires_manual_review": requires_manual_review
        }
    ), 200


@test_attempt_bp.route('/attempts/<string:assignment_id>/abandon', methods=['POST'])
@jwt_required()
@attempt_token_required()
def abandon_test(assignment_id: str):
    user_id = get_jwt_identity()
    claims = get_jwt()
    attempt_id = claims.get("attempt_id")

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if attempt['status'] != TestAttemptStatus.IN_PROGRESS.value:
        return jsonify(success=False, message="Cannot abandon finished test"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    # Update attempt status
    attempt['status'] = TestAttemptStatus.ABANDONED.value
    attempt['end_time'] = datetime.now(timezone.utc).isoformat()

    test_attempt = convert_attempt_to_embedded(attempt, assignment_id, len(assignment.attempts_made) + 1)
    assignment.attempts_made.append(test_attempt)
    user.save()

    redis_client.delete_attempt(attempt_id)

    return jsonify(success=True, message="Test abandoned"), 200


@test_attempt_bp.route('/attempts/current', methods=['GET'])
@jwt_required()
@attempt_token_required()
def get_current_attempt():
    claims = get_jwt()
    attempt_id = claims.get("attempt_id")

    attempt = redis_client.get_attempt(attempt_id)
    if not attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    return jsonify(success=True, data=attempt), 200
