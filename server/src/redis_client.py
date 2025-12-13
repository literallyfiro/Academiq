import json
import redis
from typing import Optional, Dict, Any
from config import Config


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

    def save_attempt(self, attempt_id: str, attempt_data: Dict[str, Any], ttl: int = 86400):
        self.client.setex(
            f"attempt:{attempt_id}",
            ttl,
            json.dumps(attempt_data)
        )

    def delete_attempt(self, attempt_id: str):
        self.client.delete(f"attempt:{attempt_id}")

    def save_answer(self, attempt_id: str, question_id: str, response_data: Dict[str, Any]):
        attempt = self.get_attempt(attempt_id)
        if not attempt:
            return False

        answers = attempt.get('answers', [])
        answers = [a for a in answers if a.get('question_id') != question_id]
        answers.append({
            'question_id': question_id,
            'response_data': response_data
        })
        attempt['answers'] = answers

        self.save_attempt(attempt_id, attempt)
        return True


redis_client = RedisClient()
