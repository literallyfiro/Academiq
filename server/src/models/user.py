from datetime import datetime, timezone
from enum import Enum

from mongoengine import *


class RegistrationRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    TEST_MANAGER = "TEST_MANAGER"


class TestAssignment(EmbeddedDocument):
    test_id = ObjectIdField(required=True)
    assigned_at = DateTimeField(default=datetime.now(timezone.utc))
    attempts_made = ListField(DateTimeField(), default=[])


class User(Document):
    username = StringField(required=True, unique=True)
    password_hash = StringField(required=True)
    email = StringField(required=True, unique=True)
    registration_request_status = EnumField(required=True, enum=RegistrationRequestStatus,
                                            default=RegistrationRequestStatus.PENDING)
    role = EnumField(required=True, enum=UserRole, default=UserRole.USER)
    created_at = DateTimeField(required=True, default=datetime.now(timezone.utc))
    assigned_tests = ListField(EmbeddedDocumentField(TestAssignment))
