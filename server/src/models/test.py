from datetime import datetime, timezone
from enum import Enum
from mongoengine import *

from models.question import Question


class TestStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"


class TestSettings(EmbeddedDocument):
    enforce_fullscreen = BooleanField(default=False)
    detect_tab_switch = BooleanField(default=False)
    disable_copy_paste = BooleanField(default=False)
    randomize_questions = BooleanField(default=False)
    total_time_seconds = IntField(default=0)  # 0 = no time limit
    max_attempts = IntField(default=1)


class Test(Document):
    title = StringField(required=True, unique=True)
    description = StringField()
    created_by = ObjectIdField(required=True)
    status = EnumField(TestStatus, default=TestStatus.DRAFT)
    questions = ListField(EmbeddedDocumentField(Question))
    settings = EmbeddedDocumentField(TestSettings, default=TestSettings)
    created_at = DateTimeField(default=datetime.now(timezone.utc))
    updated_at = DateTimeField(default=datetime.now(timezone.utc))
