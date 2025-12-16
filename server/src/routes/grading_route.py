from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from decorators import role_required, require_fields
from models.user import UserRole, User
from models.test import Test
from models.test_assignment import TestAttemptStatus
from commands.grading_command import (
    ManualGradeCommand,
    AddFeedbackCommand
)
from route_utils import get_user_or_404

grading_bp = Blueprint('grading', __name__)


def get_attempt_and_answer(user_id: str, assignment_id: str, attempt_id: str, question_id: str):
    user = User.objects(id=user_id).first()
    if not user:
        return None, None, "User not found"

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return None, None, "Assignment not found"

    attempt = assignment.get_attempt(attempt_id=attempt_id)
    if not attempt:
        return None, None, "Attempt not found"

    answer = attempt.get_question_answer(question_id=question_id)
    if not answer:
        return None, None, "Answer not found"

    return attempt, answer, None


@grading_bp.route('/users/<string:user_id>/assignments/<string:assignment_id>/attempts/<string:attempt_id>/grade',
                  methods=['POST'])
@jwt_required()
@require_fields('question_id', 'points_awarded')
@role_required(UserRole.TEST_MANAGER)
def grade_answer(user_id: str, assignment_id: str, attempt_id: str):
    data = request.get_json()
    question_id = data.get('question_id')
    points_awarded = data.get('points_awarded')
    feedback = data.get('feedback', '')

    try:
        points_awarded = float(points_awarded)
    except (TypeError, ValueError):
        return jsonify(success=False, message="points_awarded must be a number"), 400

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    attempt, answer, error = get_attempt_and_answer(user_id, assignment_id, attempt_id, question_id)
    if error:
        return jsonify(success=False, message=error), 404

    test = Test.objects(id=assignment.test_id).first()
    question_def = test.find_question(question_id)

    if question_def and points_awarded > question_def.points:
        return jsonify(
            success=False,
            message=f"Points awarded ({points_awarded}) cannot exceed question max ({question_def.points})"
        ), 400

    command = ManualGradeCommand(answer, points_awarded, feedback)
    command.execute()

    # Recalculate total score
    attempt.total_score = sum(ans.grading.score for ans in attempt.answers if ans.grading.is_graded)

    # Check if all answers are graded
    all_graded = all(ans.grading.is_graded for ans in attempt.answers)
    if all_graded and attempt.status == TestAttemptStatus.IN_REVIEW:
        attempt.status = TestAttemptStatus.GRADED

    user.save()

    return jsonify(
        success=True,
        message="Answer graded successfully",
        data={
            "score": answer.grading.score,
            "feedback": answer.grading.feedback,
            "attempt_total_score": attempt.total_score,
            "attempt_status": attempt.status.value
        }
    ), 200


@grading_bp.route('/users/<string:user_id>/assignments/<string:assignment_id>/attempts/<string:attempt_id>/feedback',
                  methods=['POST'])
@jwt_required()
@require_fields('question_id', 'feedback')
@role_required(UserRole.TEST_MANAGER)
def add_feedback(user_id: str, assignment_id: str, attempt_id: str):
    data = request.get_json()
    question_id = data.get('question_id')
    feedback = data.get('feedback')

    attempt, answer, error = get_attempt_and_answer(user_id, assignment_id, attempt_id, question_id)
    if error:
        return jsonify(success=False, message=error), 404

    command = AddFeedbackCommand(answer, feedback)
    command.execute()

    user = User.objects(id=user_id).first()
    user.save()

    return jsonify(
        success=True,
        message="Feedback added successfully",
        data={"feedback": answer.grading.feedback}
    ), 200


@grading_bp.route('/users/<string:user_id>/assignments/<string:assignment_id>/attempts/<string:attempt_id>',
                  methods=['GET'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def get_attempt_for_review(user_id: str, assignment_id: str, attempt_id: str):
    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    attempt = assignment.get_attempt(attempt_id=attempt_id)
    if not attempt:
        return jsonify(success=False, message="Attempt not found"), 404

    test = Test.objects(id=assignment.test_id).first()

    answers_data = []
    for answer in attempt.answers:
        question_def = test.find_question(answer.question_id)

        answers_data.append({
            'question_id': answer.question_id,
            'question_text': question_def.text if question_def else "Unknown",
            'question_points': question_def.points if question_def else 0,
            'grading_mode': question_def.grading_mode if question_def else "MANUAL",
            'response_data': answer.response_data,
            'grading': {
                'is_graded': answer.grading.is_graded,
                'is_correct': answer.grading.is_correct,
                'score': answer.grading.score,
                'feedback': answer.grading.feedback or ''
            }
        })

    return jsonify(
        success=True,
        data={
            'attempt_id': str(attempt.attempt_id),
            'attempt_number': attempt.attempt_number,
            'start_time': attempt.start_time.isoformat() if attempt.start_time else None,
            'end_time': attempt.end_time.isoformat() if attempt.end_time else None,
            'status': attempt.status.value,
            'total_score': attempt.total_score,
            'tab_switch_count': attempt.tab_switch_count,
            'overall_feedback': attempt.overall_feedback or '',
            'answers': answers_data,
            'test_title': test.title
        }
    ), 200


@grading_bp.route('/pending-reviews', methods=['GET'])
@jwt_required()
@role_required(UserRole.TEST_MANAGER)
def get_pending_reviews():
    users = User.objects(**{'assigned_tests.attempts_made.status': TestAttemptStatus.IN_REVIEW}).only('username',
                                                                                                      'assigned_tests')

    pending_reviews = []
    test_cache = {}

    for user in users:
        for assignment in user.assigned_tests:
            # skip assignments without any in-review attempts
            in_review_attempts = [a for a in assignment.attempts_made if a.status == TestAttemptStatus.IN_REVIEW]
            if not in_review_attempts:
                continue

            test_id = assignment.test_id
            if test_id not in test_cache:
                t = Test.objects(id=test_id).only('title').first()
                test_cache[test_id] = t.title if t else "Unknown"

            for attempt in in_review_attempts:
                ungraded_count = sum(1 for ans in attempt.answers if not getattr(ans.grading, 'is_graded', False))
                pending_reviews.append({
                    'user_id': str(user.id),
                    'username': user.username,
                    'assignment_id': str(assignment.id),
                    'attempt_id': str(attempt.attempt_id),
                    'test_title': test_cache[test_id],
                    'submitted_at': attempt.end_time.isoformat() if attempt.end_time else None,
                    'ungraded_answers': ungraded_count,
                    'total_answers': len(attempt.answers)
                })

    return jsonify(success=True, data=pending_reviews), 200


@grading_bp.route(
    '/users/<string:user_id>/assignments/<string:assignment_id>/attempts/<string:attempt_id>/overall-feedback',
    methods=['POST'])
@jwt_required()
@require_fields('feedback')
@role_required(UserRole.TEST_MANAGER)
def add_overall_feedback(user_id: str, assignment_id: str, attempt_id: str):
    data = request.get_json()
    feedback = data.get('feedback')

    user, error = get_user_or_404(user_id)
    if error:
        return error

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        return jsonify(success=False, message="Assignment not found"), 404

    attempt = assignment.get_attempt(attempt_id=attempt_id)
    if not attempt:
        return jsonify(success=False, message="Attempt not found"), 404

    attempt.overall_feedback = feedback
    user.save()

    return jsonify(success=True, message="Overall feedback added successfully"), 200
