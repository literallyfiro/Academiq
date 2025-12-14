from enum import Enum
from typing import Dict, Any

from bson import ObjectId
from mongoengine import *


class GradingMode(str, Enum):
    AUTO = "AUTO"
    MANUAL = "MANUAL"


class ValidationResult(EmbeddedDocument):
    is_correct = BooleanField(required=True)
    partial_credit_ratio = FloatField(required=True, min_value=0.0, max_value=1.0)
    feedback = StringField()


class Question(EmbeddedDocument):
    meta = {'allow_inheritance': True}  # To enable polymorphism in MongoEngine

    id = ObjectIdField(required=True, default=ObjectId)
    text = StringField(required=True)
    points = IntField(required=True, default=1, min_value=0)
    grading_mode = StringField(required=True, choices=[e.value for e in GradingMode], default=GradingMode.AUTO.value)

    def supports_auto_grading(self) -> bool:
        """Override in subclasses that don't support auto-grading"""
        return True

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        """Override in subclasses to implement validation logic"""
        raise NotImplementedError(f"{self.__class__.__name__} must implement validate_answer")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "text": self.text,
            "points": self.points,
            "grading_mode": self.grading_mode,
            "type": self.__class__.__name__
        }


class MultiChoiceQuestion(Question):
    options = ListField(StringField(), required=True)
    correct_option_indices = ListField(IntField(), required=True)

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        selected = response_data.get("selected_option")
        is_correct = selected in self.correct_option_indices
        return ValidationResult(
            is_correct=is_correct,
            partial_credit_ratio=1.0 if is_correct else 0.0
        )


class NumericQuestion(Question):
    correct_value = FloatField(required=True)
    tolerance = FloatField(default=0.0, min_value=0.0)
    min_value = FloatField()
    max_value = FloatField()

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        try:
            user_value = float(response_data.get("value"))
        except (TypeError, ValueError):
            return ValidationResult(is_correct=False, partial_credit_ratio=0.0)

        is_correct = abs(user_value - self.correct_value) <= self.tolerance
        return ValidationResult(
            is_correct=is_correct,
            partial_credit_ratio=1.0 if is_correct else 0.0
        )


class TrueFalseQuestion(Question):
    correct_value = BooleanField(required=True)

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        user_value = response_data.get("value")
        is_correct = user_value == self.correct_value
        return ValidationResult(
            is_correct=is_correct,
            partial_credit_ratio=1.0 if is_correct else 0.0
        )


class CheckboxQuestion(Question):
    options = ListField(StringField(), required=True)
    correct_option_indices = ListField(IntField(), required=True)
    allow_partial_credit = BooleanField(default=True)

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        selected = set(response_data.get("selected_options", []))
        correct = set(self.correct_option_indices)

        is_correct = selected == correct

        if self.allow_partial_credit and correct:
            intersection = len(selected.intersection(correct))
            union = len(selected.union(correct))
            # Partial credit based on Jaccard similarity
            partial_credit_ratio = intersection / union if union > 0 else 0.0
        else:
            partial_credit_ratio = 1.0 if is_correct else 0.0

        return ValidationResult(
            is_correct=is_correct,
            partial_credit_ratio=partial_credit_ratio
        )


class CompletionQuestion(Question):
    correct_text = MapField(field=StringField(), required=True)
    case_sensitive = BooleanField(default=False)
    allow_partial_credit = BooleanField(default=True)

    def supports_auto_grading(self) -> bool:
        return True

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        user_text = response_data.get("text", {})
        total_blanks = len(self.correct_text)
        correct_count = 0

        for blank_id, correct_answer in self.correct_text.items():
            user_answer = user_text.get(blank_id, "")
            if not self.case_sensitive:
                correct_answer = correct_answer.lower()
                user_answer = user_answer.lower()
            if user_answer.strip() == correct_answer.strip():
                correct_count += 1

        is_correct = correct_count == total_blanks
        partial_credit_ratio = (
            correct_count / total_blanks if self.allow_partial_credit and total_blanks > 0
            else (1.0 if is_correct else 0.0)
        )

        return ValidationResult(
            is_correct=is_correct,
            partial_credit_ratio=partial_credit_ratio
        )


class CodingQuestion(Question):
    starter_code = StringField()
    expected_output = StringField()
    time_limit_ms = LongField(default=2000, min_value=1)
    memory_limit_mb = IntField(default=256, min_value=1)

    def supports_auto_grading(self) -> bool:
        return False

    def validate_answer(self, response_data: Dict[str, Any]) -> ValidationResult:
        raise NotImplementedError("TODO not implemented yet.")


def create_question(question_type: str, **kwargs) -> Question:
    type_map = {
        "multi_choice": MultiChoiceQuestion,
        "numeric": NumericQuestion,
        "true_false": TrueFalseQuestion,
        "checkbox": CheckboxQuestion,
        "completion": CompletionQuestion,
        "coding": CodingQuestion,
    }

    cls = type_map.get(question_type)
    if not cls:
        raise ValueError(f"Unknown question_type: {question_type}")

    return cls(**kwargs)
