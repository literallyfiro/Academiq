def register_blueprints(app):
    from .auth import auth_bp
    from .registration_admin import reg_bp

    app.register_blueprint(auth_bp, url_prefix='/users')
    app.register_blueprint(reg_bp, url_prefix='/registration-requests')