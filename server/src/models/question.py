from typing import Dict, Any

from bson import ObjectId
from mongoengine import *


class ValidationResult(EmbeddedDocument):
    is_correct = BooleanField(required=True)
    partial_credit_ratio = FloatField(required=True)
    passed_tests = IntField(required=True)
    max_memory_mb = IntField()
    max_time_ms = LongField()


class Question(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    text = StringField(required=True)
    starter_code = StringField()
    expected_output = StringField()
    time_limit_ms = LongField(default=2000, min_value=1)
    memory_limit_mb = IntField(default=256, min_value=1)

    def validate_answer(self, code_submitted: str) -> ValidationResult:
        raise NotImplementedError(f"not implemented yet")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "text": self.text,
            "starter_code": self.starter_code,
            "expected_output": self.expected_output,
            "time_limit_ms": self.time_limit_ms,
            "memory_limit_mb": self.memory_limit_mb,
        }
