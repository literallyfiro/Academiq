from datetime import datetime, timezone
from enum import Enum

from mongoengine import *

from models.test import TestAttempt


class RegistrationRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    TEST_MANAGER = "TEST_MANAGER"


class TestAssignment(Document):
    test_id = ObjectIdField(required=True)
    assigned_at = DateTimeField(default=datetime.utcnow)
    attempts_made = ListField(EmbeddedDocumentField(TestAttempt), default=[])
    due_date = DateTimeField(null=True)

    meta = {
        'indexes': [
            ('test_id', 'assigned_at')
        ]
    }


class User(Document):
    username = StringField(required=True, unique=True)
    password_hash = StringField(required=True)
    email = StringField(required=True, unique=True)
    registration_request_status = EnumField(required=True, enum=RegistrationRequestStatus,
                                            default=RegistrationRequestStatus.PENDING)
    role = EnumField(required=True, enum=UserRole, default=UserRole.USER)
    created_at = DateTimeField(required=True, default=datetime.utcnow)
    assigned_tests = ListField(ReferenceField(TestAssignment))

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
                    'test_id': str(assignment.test_id),
                    'assigned_at': assignment.assigned_at.isoformat(),
                    'attempts_made': [attempt.isoformat() for attempt in assignment.attempts_made]
                }
                for assignment in self.assigned_tests
            ]
        }
