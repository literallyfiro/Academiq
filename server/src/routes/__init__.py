def register_blueprints(app):
    from .auth_route import auth_bp
    from .registration_admin_route import reg_bp
    from .tests_management_route import tests_bp
    from .test_attempt_route import test_attempt_bp
    from .grading_route import grading_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(reg_bp, url_prefix='/registration-requests')
    app.register_blueprint(tests_bp, url_prefix='/tests-management')
    app.register_blueprint(test_attempt_bp, url_prefix='/test-attempts')
    app.register_blueprint(grading_bp, url_prefix='/grading')

    # Web UI
    from .webui_route import web_bp
    app.register_blueprint(web_bp)
