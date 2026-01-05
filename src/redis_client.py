import json
from typing import Optional, Dict, Any

import redis

from config import Config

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

    def get_attempt(self, assignment_id: str) -> Optional[Dict[str, Any]]:
        data = self.client.get(f"attempt:{assignment_id}")
        if data:
            return json.loads(data)
        return None

    def save_attempt(self, assignment_id: str, attempt_data: Dict[str, Any]):
        self.client.setex(
            f"attempt:{assignment_id}",
            DEFAULT_TTL,
            json.dumps(attempt_data)
        )

        user_id = attempt_data.get('user_id')

        self.client.setex(f"active_attempt:{user_id}", DEFAULT_TTL, assignment_id)

    def delete_attempt(self, assignment_id: str):
        attempt_data = self.get_attempt(assignment_id)

        self.client.delete(f"attempt:{assignment_id}")

        if attempt_data and attempt_data.get('user_id'):
            self.clear_active_attempt_index(attempt_data['user_id'])

    def clear_active_attempt_index(self, user_id: str):
        self.client.delete(f"active_attempt:{user_id}")

    def get_active_attempt_assignment_id(self, user_id: str) -> Optional[str]:
        return self.client.get(f"active_attempt:{user_id}")

    def get_active_attempt(self, user_id: str) -> Optional[Dict[str, Any]]:
        assignment_id = self.get_active_attempt_assignment_id(user_id)
        if assignment_id:
            attempt = self.get_attempt(assignment_id)
            if attempt:
                return attempt
            else:
                self.clear_active_attempt_index(user_id)
        return None

    def close(self):
        self.client.close()


redis_client = RedisClient()
