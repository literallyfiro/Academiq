from urllib.parse import urlsplit

import flask_login
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required

from datetime import datetime, timezone
from forms.auth_forms import LoginForm, RegistrationForm
from models.question import Language
from models.test import Test
from models.user import User
from password import hash_password
from redis_client import redis_client

web_bp = Blueprint('web', __name__)


@web_bp.route("/")
def home():
    return render_template("index.html")


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    cur = flask_login.current_user
    if cur is not None and cur.is_authenticated:
        return redirect(url_for('web.dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.objects(email=form.email.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Invalid email or password', 'error')
            return redirect(url_for('web.login'))

        # Check if user registration is approved
        if user.registration_request_status == 'PENDING':
            flash('Your registration request is still pending approval.', 'warning')
            return redirect(url_for('web.login'))
        if user.registration_request_status == 'REJECTED':
            flash('Your registration request has been rejected.', 'warning')
            return redirect(url_for('web.login'))

        flask_login.login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        if not next_page or urlsplit(next_page).netloc != '':
            next_page = url_for('web.dashboard')
        return redirect(next_page)

    return render_template("auth/login.html", form=form)


@web_bp.route("/register", methods=["GET", "POST"])
def register():
    cur = flask_login.current_user
    if cur is not None and cur.is_authenticated:
        return redirect(url_for('web.dashboard'))

    form = RegistrationForm()
    if form.validate_on_submit():
        password_hash = hash_password(form.password.data)
        user = User(
            username=form.username.data,
            email=form.email.data,
            password_hash=password_hash
        )
        user.save()
        flash('Registration successful! Please wait for approval.', 'success')
        return redirect(url_for('web.login'))

    return render_template("auth/register.html", form=form)


@web_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    flask_login.logout_user()
    return redirect(url_for('web.home'))


@web_bp.route("/dashboard")
@login_required
def dashboard():
    # check if user has an active test attempt
    cur = flask_login.current_user
    active_assignment = redis_client.get_active_attempt_assignment_id(str(cur.id))
    if active_assignment:
        return redirect(url_for('web.test_session', active_assignment_id=active_assignment))

    # tests managed by the user
    managed_tests = []
    if cur.role in ['TEST_MANAGER', 'ADMIN']:
        tests = Test.objects()
        managed_tests = [test.to_dict() for test in tests]

    return render_template("dashboard/dashboard.html", managed_tests=managed_tests)


@web_bp.route("/dashboard/admin")
@login_required
def admin_dashboard():
    cur = flask_login.current_user
    if cur.role != 'ADMIN':
        return redirect(url_for('web.dashboard'))
    return render_template("dashboard/admin_console.html")


@web_bp.route("/tests/<string:test_id>/manage")
@login_required
def manage_test(test_id: str):
    cur = flask_login.current_user
    if cur.role != 'TEST_MANAGER' and cur.role != 'ADMIN':
        return redirect(url_for('web.dashboard'))

    test = Test.objects(id=test_id).first()
    if not test:
        flash("Test not found.", "error")
        return redirect(url_for('web.dashboard'))

    available_languages = [lang.value for lang in Language]

    return render_template("tests/test_management.html", test=test, available_languages=available_languages)


@web_bp.route("/attempts/<string:assignment_id>/view")
@login_required
def view_attempt(assignment_id: str):
    user = flask_login.current_user

    assignment = user.get_assigned_test(assignment_id)
    if not assignment:
        flash("Test assignment not found.", "error")
        return redirect(url_for('web.dashboard'))

    attempt = assignment.attempt
    if not attempt:
        flash("Test attempt not found.", "error")
        return redirect(url_for('web.dashboard'))

    test = assignment.test

    return render_template(
        "tests/view_attempt.html",
        attempt=attempt,
        assignment=assignment,
        test=test
    )


@web_bp.route("/tests/<string:assignment_id>/view")
@login_required
def view_assignment(assignment_id: str):
    user = flask_login.current_user
    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        flash("Test assignment not found.", "error")
        return redirect(url_for('web.dashboard'))

    test = assignment.test
    return render_template("tests/take_test_launcher.html", assignment=assignment, test=test)


@web_bp.route("/tests/session/<string:assignment_id>")
@login_required
def test_session(assignment_id: str):
    user = flask_login.current_user

    attempt = redis_client.get_attempt(assignment_id)
    if not attempt:
        flash("Test session not found or expired.", "error")
        return redirect(url_for('web.dashboard'))

    if attempt.get('user_id') != str(user.id):
        flash("Unauthorized access to test session.", "error")
        return redirect(url_for('web.dashboard'))

    assignment = user.get_assigned_test(assignment_id=assignment_id)
    if not assignment:
        flash("Test assignment not found.", "error")
        return redirect(url_for('web.dashboard'))

    # Calculate time remaining
    current_time = datetime.now(timezone.utc)

    expires_at_str = attempt.get('expires_at')
    expires_at = datetime.fromisoformat(expires_at_str)

    time_delta = expires_at - current_time
    time_remaining = max(0, int(time_delta.total_seconds()))

    if time_remaining <= 0:
        time_remaining = 100000
    # ---

    current_code = assignment.test.question.starter_code
    if attempt.get('code_submitted') is not None:
        current_code = attempt.get('code_submitted')

    current_app.logger.info(f"Time remaining: {time_remaining} seconds")
    current_app.logger.info(f"Current code: {current_code}")

    return render_template(
        "tests/take_session.html",
        active_assignment_id=assignment_id,
        assignment=assignment,
        test=assignment.test,
        time_remaining=time_remaining,
        current_code=current_code
    )
