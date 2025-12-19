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

    def get_attempt(self, attempt_id: str) -> Optional[Dict[str, Any]]:
        data = self.client.get(f"attempt:{attempt_id}")
        if data:
            return json.loads(data)
        return None

    def save_attempt(self, attempt_id: str, attempt_data: Dict[str, Any], ttl: int = DEFAULT_TTL):
        self.client.setex(
            f"attempt:{attempt_id}",
            ttl,
            json.dumps(attempt_data)
        )

        user_id = attempt_data.get('user_id')

        self.client.setex(f"active_attempt:{user_id}", ttl, attempt_id)

    def delete_attempt(self, attempt_id: str):
        attempt_data = self.get_attempt(attempt_id)

        self.client.delete(f"attempt:{attempt_id}")

        if attempt_data and attempt_data.get('user_id'):
            self.clear_active_attempt_index(attempt_data['user_id'])

    def clear_active_attempt_index(self, user_id: str):
        self.client.delete(f"active_attempt:{user_id}")

    def get_active_attempt_id(self, user_id: str) -> Optional[str]:
        return self.client.get(f"active_attempt:{user_id}")

    def get_active_attempt(self, user_id: str) -> Optional[Dict[str, Any]]:
        attempt_id = self.get_active_attempt_id(user_id)
        if attempt_id:
            attempt = self.get_attempt(attempt_id)
            if attempt:
                return attempt
            else:
                self.clear_active_attempt_index(user_id)
        return None


redis_client = RedisClient()
