import os
import signal
import sys

from flask import Flask
from flask_login import LoginManager

from config import Config
from mongoengine import connect, disconnect

from models.user import User, RegistrationRequestStatus, UserRole
from redis_client import redis_client
from routes import register_blueprints

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

login_manager = LoginManager()


def create_app(config_class=Config):
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static")
    )

    app.config.from_object(config_class)

    login_manager.init_app(app)
    from models.user import User as UserModel
    login_manager.user_loader(UserModel.load_user)
    login_manager.login_view = 'web.login'

    connect(host=Config.MONGODB_URI)

    if Config.DEBUG and Config.TEST_USERS_ENABLED:
        create_test_users()

    register_blueprints(app)
    return app


def create_test_users():
    from password import hash_password

    password_hash = hash_password("admin")
    admin = User(
        email="admin@example.com",
        username="admin",
        password_hash=password_hash,
        registration_request_status=RegistrationRequestStatus.APPROVED,
        role=UserRole.ADMIN
    )
    if not User.objects(username="admin").first():
        admin.save()

    password_hash = hash_password("test")
    test = User(
        email="test@example.com",
        username="test",
        password_hash=password_hash,
        registration_request_status=RegistrationRequestStatus.APPROVED,
        role=UserRole.TEST_MANAGER
    )
    if not User.objects(username="test").first():
        test.save()


def signal_handler(signum, frame):
    print("Shutting down...")
    try:
        disconnect()  # Disconnect MongoDB
        print("MongoDB disconnected")
    except Exception as e:
        print(f"Error disconnecting MongoDB: {e}")

    try:
        redis_client.close()
        print("Redis connection closed")
    except Exception as e:
        print(f"Error closing Redis connection: {e}")

    sys.exit(0)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    application = create_app()

    from waitress import serve

    serve(application, host="0.0.0.0", port=Config.PORT)
    # application.run(host='0.0.0.0', port=Config.PORT, debug=Config.DEBUG) # For development only
