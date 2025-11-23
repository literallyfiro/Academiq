def register_blueprints(app):
    from .auth_route import auth_bp
    from .registration_admin_route import reg_bp
    from .tests_management_route import tests_bp

    app.register_blueprint(auth_bp, url_prefix='/users')
    app.register_blueprint(reg_bp, url_prefix='/registration-requests')
    app.register_blueprint(tests_bp, url_prefix='/tests-management')