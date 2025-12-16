from datetime import datetime
from enum import Enum

from bson import ObjectId
from mongoengine import *


class TestAttemptStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    IN_REVIEW = "IN_REVIEW"
    GRADED = "GRADED"
    ABANDONED = "ABANDONED"


class AnswerGrading(EmbeddedDocument):
    is_graded = BooleanField(default=False)
    is_correct = BooleanField(default=False)
    score = FloatField(default=0.0)
    feedback = StringField()


class TestAnswer(EmbeddedDocument):
    question_id = StringField(required=True)
    response_data = DictField()
    grading = EmbeddedDocumentField(AnswerGrading, default=AnswerGrading)


class TestAttempt(EmbeddedDocument):
    attempt_id = ObjectIdField(default=lambda: ObjectId(), required=True)
    attempt_number = IntField(required=True)
    assignment_id = ObjectIdField(required=True)
    start_time = DateTimeField(default=datetime.utcnow)
    end_time = DateTimeField()
    status = EnumField(TestAttemptStatus, default=TestAttemptStatus.IN_PROGRESS)
    tab_switch_count = IntField(default=0)
    answers = ListField(EmbeddedDocumentField(TestAnswer), default=[])
    total_score = FloatField(default=0.0)
    overall_feedback = StringField()

    def get_question_answer(self, question_id: str):
        for answer in self.answers:
            if answer.question_id == question_id:
                return answer
        return None


class TestAssignment(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    test_id = ObjectIdField(required=True)
    assigned_at = DateTimeField(default=datetime.utcnow)
    attempts_made = ListField(EmbeddedDocumentField(TestAttempt), default=[])
    due_date = DateTimeField(null=True)

    meta = {
        'indexes': [
            ('test_id', 'assigned_at')
        ]
    }

    def get_attempt(self, attempt_id: str):
        for attempt in self.attempts_made:
            if str(attempt.attempt_id) == str(attempt_id):
                return attempt
        return None
