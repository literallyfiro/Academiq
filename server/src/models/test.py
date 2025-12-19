from datetime import datetime
from enum import Enum

from mongoengine import *

from models.question import Question


class TestStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"


class TestSettings(EmbeddedDocument):
    enforce_fullscreen = BooleanField(default=False)
    total_time_seconds = IntField(default=3000) # Default to 50 minutes


class Test(Document):
    title = StringField(required=True, unique=True)
    description = StringField()
    created_by = ObjectIdField(required=True)
    status = EnumField(TestStatus, default=TestStatus.DRAFT)
    question = EmbeddedDocumentField(Question, required=False)
    settings = EmbeddedDocumentField(TestSettings, default=TestSettings)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)
    published_at = DateTimeField()

    def to_dict(self):
        return {
            "id": str(self.id),
            "title": self.title,
            "description": self.description,
            "created_by": str(self.created_by),
            "status": self.status.value,
            "question": self.question.to_dict() if self.question else None,
            "settings": {
                "enforce_fullscreen": self.settings.enforce_fullscreen,
                "total_time_seconds": self.settings.total_time_seconds,
            },
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "published_at": self.published_at.isoformat() if self.published_at else None,
        }
