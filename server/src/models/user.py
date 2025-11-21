from datetime import datetime, timezone
from enum import Enum

from mongoengine import Document, StringField, DateTimeField


class RegistrationRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    TEST_MANAGER = "TEST_MANAGER"


class User(Document):
    username = StringField(required=True, unique=True)
    password_hash = StringField(required=True)
    email = StringField(required=True, unique=True)
    registration_request_status = StringField(
        required=True,
        choices=[status.value for status in RegistrationRequestStatus],
        default=RegistrationRequestStatus.PENDING.value
    )
    role = StringField(
        required=True,
        choices=[role.value for role in UserRole],
        default=UserRole.USER.value
    )
    created_at = DateTimeField(required=True, default=datetime.now(timezone.utc))
    updated_at = DateTimeField(required=True, default=datetime.now(timezone.utc))
