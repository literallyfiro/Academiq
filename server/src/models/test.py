from datetime import datetime, timezone
from enum import Enum

from bson import ObjectId
from mongoengine import *

from models.question import Question


class TestStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"


class TestSettings(EmbeddedDocument):
    enforce_fullscreen = BooleanField(default=False)
    detect_tab_switch = BooleanField(default=False)
    disable_copy_paste = BooleanField(default=False)
    randomize_questions = BooleanField(default=False)
    total_time_seconds = IntField(default=0)  # 0 = no time limit
    max_attempts = IntField(default=1)


class Test(Document):
    title = StringField(required=True, unique=True)
    description = StringField()
    created_by = ObjectIdField(required=True)
    status = EnumField(TestStatus, default=TestStatus.DRAFT)
    questions = ListField(EmbeddedDocumentField(Question))
    settings = EmbeddedDocumentField(TestSettings, default=TestSettings)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def find_question(self, question_id: str):
        """Find a question in a test by ID"""
        for question in self.questions:
            if str(question.id) == question_id:
                return question
        return None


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
