from datetime import datetime
from enum import Enum

from bson import ObjectId
from mongoengine import *

from models.question import ValidationResult
from models.test import Test


class TestAttemptStatus(str, Enum):
    IN_REVIEW = "IN_REVIEW"
    GRADED = "GRADED"
    ABANDONED = "ABANDONED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class TestAnswer(EmbeddedDocument):
    code_submitted = StringField()
    validation_result = EmbeddedDocumentField(ValidationResult, null=True)


class TestAttempt(EmbeddedDocument):
    attempt_id = ObjectIdField(default=lambda: ObjectId(), required=True)
    assignment_id = ObjectIdField(required=True)
    start_time = DateTimeField(default=datetime.utcnow)
    end_time = DateTimeField()
    status = EnumField(TestAttemptStatus)
    tab_switch_count = IntField(default=0)
    answer = EmbeddedDocumentField(TestAnswer, null=True)


class TestAssignment(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    test = ReferenceField(Test, required=True)
    assigned_at = DateTimeField(default=datetime.utcnow)
    attempt = EmbeddedDocumentField(TestAttempt, null=True)

    meta = {
        'indexes': [
            ('test_id', 'assigned_at')
        ]
    }
