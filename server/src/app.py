from flask import Flask
from flask_jwt_extended import JWTManager
from config import Config
from mongoengine import connect

from models.user import User, RegistrationRequestStatus, UserRole
from routes import register_blueprints

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    JWTManager(app)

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


if __name__ == '__main__':
    application = create_app()
    application.run(host='0.0.0.0', port=Config.PORT, debug=Config.DEBUG)
