from flask import Flask
from flask_jwt_extended import JWTManager
from config import Config
from mongoengine import connect
from routes import register_blueprints


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    JWTManager(app)

    connect(host=Config.MONGODB_URI)

    register_blueprints(app)
    return app


if __name__ == '__main__':
    application = create_app()
    application.run(host='0.0.0.0', port=Config.PORT, debug=Config.DEBUG)
