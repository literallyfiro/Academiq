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

    def to_dict(self):
        return {
            'code_submitted': self.code_submitted,
            'validation_result': self.validation_result.to_dict() if self.validation_result else None
        }


class TestAttempt(EmbeddedDocument):
    start_time = DateTimeField(default=datetime.utcnow)
    end_time = DateTimeField()
    status = EnumField(TestAttemptStatus)
    answer = EmbeddedDocumentField(TestAnswer, null=True)

    def to_dict(self):
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'status': self.status.value if self.status else None,
            'answer': self.answer.to_dict() if self.answer else None
        }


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
