from urllib.parse import urlsplit

import flask_login
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required

from forms.auth_forms import LoginForm, RegistrationForm
from models.user import User
from password import hash_password

web_bp = Blueprint('web', __name__)


@web_bp.route("/")
def home():
    return render_template("index.html")


@web_bp.route("/login", methods=["GET", "POST"])
def login():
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
    return render_template("dashboard/dashboard.html")


@web_bp.route("/dashboard/admin")
@login_required
def admin_dashboard():
    cur = flask_login.current_user
    if cur.role != 'ADMIN':
        return redirect(url_for('web.dashboard'))
    return render_template("dashboard/admin_console.html")
