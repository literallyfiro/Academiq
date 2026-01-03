from datetime import datetime
from enum import Enum

from flask_login import UserMixin
from mongoengine import *

from models.test_assignment import TestAssignment


class RegistrationRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    TEST_MANAGER = "TEST_MANAGER"


class User(UserMixin, Document):
    username = StringField(required=True, unique=True)
    password_hash = StringField(required=True)
    email = StringField(required=True, unique=True)
    registration_request_status = EnumField(required=True, enum=RegistrationRequestStatus,
                                            default=RegistrationRequestStatus.PENDING)
    role = EnumField(required=True, enum=UserRole, default=UserRole.USER)
    created_at = DateTimeField(required=True, default=datetime.utcnow)
    assigned_tests = ListField(EmbeddedDocumentField(TestAssignment), default=[])

    def to_dict(self):
        return {
            'id': str(self.id),
            'username': self.username,
            'email': self.email,
            'registration_request_status': self.registration_request_status.value,
            'role': self.role.value,
            'created_at': self.created_at.isoformat(),
            'assigned_tests': [
                {
                    'id': str(assignment.id),
                    'test': assignment.test.to_dict(),
                    'assigned_at': assignment.assigned_at.isoformat(),
                    'attempts_made': [str(attempt.attempt_id) for attempt in assignment.attempts_made],
                    'due_date': assignment.due_date.isoformat() if assignment.due_date else None
                }
                for assignment in self.assigned_tests
            ]
        }

    @staticmethod
    def load_user(user_id):
        return User.objects(id=user_id).first()

    def check_password(self, password_to_check):
        from password import check_password
        return check_password(password_to_check, self.password_hash)

    def get_assigned_test(self, assignment_id):
        for assignment in self.assigned_tests:
            if str(assignment.id) == str(assignment_id):
                return assignment
        return None

    def get_assignment_by_attempt(self, attempt_id):
        for assignment in self.assigned_tests:
            if assignment.attempt and str(assignment.attempt.attempt_id) == str(attempt_id):
                return assignment
        return None
