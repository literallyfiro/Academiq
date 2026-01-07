import os


class Config:
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

    # MongoDB settings
    MONGODB_URI = os.environ.get('MONGODB_URI', 'mongodb://localhost:27017/')
    MONGODB_DB = os.environ.get('MONGODB_DB', 'exam_platform')

    # Redis settings
    REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
    REDIS_DB = int(os.environ.get('REDIS_DB', 0))
    REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', None)

    # File upload settings
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'uploads'

    DEBUG = bool(os.environ.get('DEBUG', False))
    PORT = int(os.environ.get('PORT', 5000))

    TEST_USERS_ENABLED = bool(os.environ.get('TEST_USERS_ENABLED', True))

    # Code execution service settings
    HACKEREARTH_CLIENT_SECRET = os.environ.get('HACKEREARTH_CLIENT_SECRET', 'your-client-secret')
