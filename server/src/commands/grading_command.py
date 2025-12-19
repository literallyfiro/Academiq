from abc import ABC, abstractmethod
from models.test_assignment import TestAnswer


class GradingCommand(ABC):
    @abstractmethod
    def execute(self) -> None:
        raise NotImplementedError("Subclasses must implement execute method")


class AutoGradeCommand(GradingCommand):
    """Command for automatic grading based on question definition"""

    def __init__(self, question, response: TestAnswer):
        self.question = question
        self.response = response

    def execute(self) -> None:
        validation = self.question.validate_answer(self.response.code_submitted)

        self.response.grading.is_graded = True
        self.response.grading.is_correct = validation.is_correct
        self.response.grading.score = validation.partial_credit_ratio * self.question.points
        self.response.grading.feedback = validation.feedback or ""


class ManualGradeCommand(GradingCommand):
    """Command for manual grading by test manager"""

    def __init__(self, response: TestAnswer, points_awarded: float, feedback: str = ""):
        self.response = response
        self.points_awarded = points_awarded
        self.feedback = feedback

    def execute(self) -> None:
        self.response.grading.is_graded = True
        self.response.grading.score = self.points_awarded
        self.response.grading.feedback = self.feedback


class AddFeedbackCommand(GradingCommand):
    """Command for adding feedback to an already graded response"""

    def __init__(self, response: TestAnswer, feedback: str):
        self.response = response
        self.feedback = feedback

    def execute(self) -> None:
        existing_feedback = self.response.grading.feedback or ""
        if existing_feedback:
            self.response.grading.feedback = f"{existing_feedback}\n{self.feedback}"
        else:
            self.response.grading.feedback = self.feedback
