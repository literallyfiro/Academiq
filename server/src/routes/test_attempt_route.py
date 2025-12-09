from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, create_access_token, get_jwt

from decorators import attempt_token_required
from models.question import GradingMode
from models.test import *
from models.user import User, TestAssignment

test_attempt_bp = Blueprint('tests', __name__)


def get_question_definition(test, question_id):
    for q in test.questions:
        if str(q.id) == str(question_id):
            return q
    return None


def get_current_attempt(assignment) -> TestAttempt:
    claims = get_jwt()
    attempt_id = claims.get("attempt_id")
    current_attempt = next(
        (a for a in assignment.attempts_made if str(a.attempt_id) == attempt_id),
        None
    )
    return current_attempt


@test_attempt_bp.route('/<string:assignment_id>/attempts', methods=['POST'])
@jwt_required()
def attempt_test(assignment_id: str):
    user_id = get_jwt_identity()
    user = User.objects(id=user_id).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    assignment: TestAssignment = next(
        (a for a in user.assigned_tests if str(a.id) == assignment_id),
        None
    )
    if not assignment:
        return jsonify(success=False, message="Test assignment not found"), 404

    test = Test.objects(id=assignment.test_id, status=TestStatus.PUBLISHED).first()
    if not test:
        return jsonify(success=False, message="Test not found or not published"), 404
    settings: TestSettings = test.settings

    if len(assignment.attempts_made) > settings.max_attempts:
        return jsonify(success=False, message="Maximum number of attempts reached"), 400

    if assignment.due_date and assignment.due_date < datetime.now(timezone.utc):
        return jsonify(success=False, message="Test assignment is past due date"), 400

    now = datetime.now(timezone.utc)
    delta = assignment.due_date - now

    new_attempt_id = ObjectId()
    token = create_access_token(
        identity=str(user_id),
        expires_delta=delta,
        additional_claims={
            "token_type": "attempt_session",
            "assignment_id": assignment_id,
            "attempt_id": str(new_attempt_id)
        }
    )

    attempt = TestAttempt(
        attempt_id=new_attempt_id,
        assignment_id=assignment.id,
        attempt_number=len(assignment.attempts_made) + 1,
        start_time=now,
        status=TestAttemptStatus.IN_PROGRESS
    )
    assignment.attempts_made.append(attempt)
    user.save()

    return jsonify(
        success=True,
        message="Test attempt session created successfully",
        data={"attempt_token": token, "expires_in": delta.total_seconds()}
    ), 200


@test_attempt_bp.route('/<string:assignment_id>/attempts/answer', methods=['POST'])
@jwt_required()
@attempt_token_required()
def submit_single_answer(assignment_id: str):
    user_id = get_jwt_identity()
    data = request.get_json()
    question_id = data.get('question_id')
    response_data = data.get('response_data')

    claims = get_jwt()
    attempt_id = claims.get("attempt_id")

    if not question_id or response_data is None:
        return jsonify(success=False, message="Missing data"), 400

    user = User.objects(id=user_id).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    assignment = next(
        (a for a in user.assigned_tests if str(a.id) == assignment_id),
        None
    )
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    current_attempt = next(
        (a for a in assignment.attempts_made if str(a.attempt_id) == attempt_id),
        None
    )

    if not current_attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if current_attempt.status != TestAttemptStatus.IN_PROGRESS:
        return jsonify(success=False, message="Test is not in progress"), 400

    test = Test.objects(id=assignment.test_id).first()
    question_def = get_question_definition(test, question_id)

    if not question_def:
        return jsonify(success=False, message="Question definition not found"), 404

    current_attempt.answers = [a for a in current_attempt.answers if a.question_id != question_id]

    new_answer = TestAnswer(
        question_id=question_id,
        response_data=response_data
    )
    current_attempt.answers.append(new_answer)
    user.save()

    return jsonify(success=True, message="Answer saved"), 200


@test_attempt_bp.route('/<string:assignment_id>/attempts/submit', methods=['POST'])
@jwt_required()
@attempt_token_required()
def submit_test(assignment_id: str):
    user_id = get_jwt_identity()

    user = User.objects(id=user_id).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    assignment = next(
        (a for a in user.assigned_tests if str(a.id) == assignment_id),
        None
    )
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    current_attempt = get_current_attempt(assignment)
    if not current_attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if current_attempt.status != TestAttemptStatus.IN_PROGRESS:
        return jsonify(success=False, message="Attempt already finalized"), 400

    test = Test.objects(id=assignment.test_id).first()

    total_score = 0.0
    requires_manual_review = False

    # Auto-grade answers where possible and mark others for manual review
    for answer in current_attempt.answers:
        q_def = get_question_definition(test, answer.question_id)

        if q_def:
            if q_def.grading_mode == GradingMode.MANUAL:
                requires_manual_review = True
                answer.grading.is_graded = False
            else:
                if q_def.supports_auto_grading():
                    validation = q_def.validate_answer(answer.response_data)
                    answer.grading.is_graded = True
                    answer.grading.is_correct = validation.is_correct
                    answer.grading.score = validation.partial_credit_ratio * q_def.points
                    answer.grading.feedback = validation.feedback
                    total_score += answer.grading.score
                else:
                    requires_manual_review = True
                    answer.grading.is_graded = False

    current_attempt.end_time = datetime.now(timezone.utc)
    current_attempt.total_score = total_score

    if requires_manual_review:
        current_attempt.status = TestAttemptStatus.IN_REVIEW
    else:
        current_attempt.status = TestAttemptStatus.GRADED

    user.save()

    return jsonify(
        success=True,
        message="Test submitted",
        data={
            "status": current_attempt.status,
            "final_score": total_score if not requires_manual_review else None
        }
    ), 200


@test_attempt_bp.route('/<string:assignment_id>/attempts/abandon', methods=['POST'])
@jwt_required()
@attempt_token_required()
def abandon_test(assignment_id: str):
    user_id = get_jwt_identity()
    user = User.objects(id=user_id).first()
    if not user:
        return jsonify(success=False, message="User not found"), 404

    assignment = next(
        (a for a in user.assigned_tests if str(a.id) == assignment_id),
        None
    )
    if not assignment or not assignment.attempts_made:
        return jsonify(success=False, message="Assignment not found"), 404

    current_attempt = get_current_attempt(assignment)
    if not current_attempt:
        return jsonify(success=False, message="Active attempt session not found"), 404

    if current_attempt.status != TestAttemptStatus.IN_PROGRESS:
        return jsonify(success=False, message="Cannot abandon finished test"), 400

    current_attempt.status = TestAttemptStatus.ABANDONED
    current_attempt.end_time = datetime.now(timezone.utc)

    user.save()
    return jsonify(success=True, message="Test abandoned"), 200
