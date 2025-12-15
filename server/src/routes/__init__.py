from flask import Blueprint


def register_blueprints(app):
    # API
    api_master_bp = Blueprint('api_master', __name__, url_prefix='/api')

    from .auth_route import auth_bp
    from .registration_admin_route import reg_bp
    from .tests_management_route import tests_bp
    from .test_attempt_route import test_attempt_bp
    from .grading_route import grading_bp

    api_master_bp.register_blueprint(auth_bp, url_prefix='/auth')
    api_master_bp.register_blueprint(reg_bp, url_prefix='/registration-requests')
    api_master_bp.register_blueprint(tests_bp, url_prefix='/tests-management')
    api_master_bp.register_blueprint(test_attempt_bp, url_prefix='/test-attempts')
    api_master_bp.register_blueprint(grading_bp, url_prefix='/grading')

    app.register_blueprint(api_master_bp)

    # Web UI
    from .webui_route import web_bp
    app.register_blueprint(web_bp)
