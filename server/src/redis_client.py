import json
from typing import Optional, Dict, Any

import redis

from config import Config
from models.test_assignment import TestAttemptStatus

DEFAULT_TTL = 86400  # 24 hours


class RedisClient:
    def __init__(self):
        self.client = redis.Redis(
            host=Config.REDIS_HOST,
            port=Config.REDIS_PORT,
            db=Config.REDIS_DB,
            password=Config.REDIS_PASSWORD,
            decode_responses=True
        )

    def get_attempt(self, attempt_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves raw attempt data by its ID."""
        data = self.client.get(f"attempt:{attempt_id}")
        if data:
            return json.loads(data)
        return None

    def save_attempt(self, attempt_id: str, attempt_data: Dict[str, Any], ttl: int = DEFAULT_TTL):
        """Saves attempt data and updates the active index if in progress."""

        self.client.setex(
            f"attempt:{attempt_id}",
            ttl,
            json.dumps(attempt_data)
        )

        user_id = attempt_data.get('user_id')
        status = attempt_data.get('status')

        if user_id and status == TestAttemptStatus.IN_PROGRESS.value:
            self.set_active_attempt_index(user_id, attempt_id, ttl)
        # We handle clearing the index during delete_attempt or on submission success

    def delete_attempt(self, attempt_id: str):
        """Deletes attempt data and clears the index for the associated user."""
        attempt_data = self.get_attempt(attempt_id)

        self.client.delete(f"attempt:{attempt_id}")

        if attempt_data and attempt_data.get('user_id'):
            self.clear_active_attempt_index(attempt_data['user_id'])

    def set_active_attempt_index(self, user_id: str, attempt_id: str, ttl: int):
        """Sets an index key for a user's *currently active* attempt."""
        # Key: active_attempt:user_id, Value: attempt_id, Expires: ttl
        self.client.setex(f"active_attempt:{user_id}", ttl, attempt_id)

    def clear_active_attempt_index(self, user_id: str):
        """Clears the index for a user's active attempt."""
        self.client.delete(f"active_attempt:{user_id}")

    def get_active_attempt_id(self, user_id: str) -> Optional[str]:
        """Gets the attempt_id from the fast index."""
        return self.client.get(f"active_attempt:{user_id}")

    def get_active_attempt(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves the active attempt data using the index."""
        attempt_id = self.get_active_attempt_id(user_id)
        if attempt_id:
            # Re-verify the status to be absolutely sure (in case of stale index)
            attempt = self.get_attempt(attempt_id)
            if attempt and attempt.get('status') == TestAttemptStatus.IN_PROGRESS.value:
                return attempt
            else:
                # Cleanup stale index entry if status is wrong
                self.clear_active_attempt_index(user_id)
        return None

    def save_answer(self, attempt_id: str, question_id: str, response_data: Dict[str, Any]):
        """Saves a single answer to the attempt data."""
        attempt = self.get_attempt(attempt_id)
        if not attempt:
            return False

        answers = attempt.get('answers', [])
        # Overwrite existing answer for this question_id
        answers = [a for a in answers if a.get('question_id') != question_id]
        answers.append({
            'question_id': question_id,
            'response_data': response_data
        })
        attempt['answers'] = answers

        ttl = self.client.ttl(f"attempt:{attempt_id}")
        if ttl <= 0:
            ttl = DEFAULT_TTL

        self.save_attempt(attempt_id, attempt, ttl=ttl)
        return True


redis_client = RedisClient()
