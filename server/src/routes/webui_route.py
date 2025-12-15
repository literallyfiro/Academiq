from flask import Blueprint, render_template, session, redirect, url_for

from models.user import User

web_bp = Blueprint('web', __name__)


@web_bp.route("/")
def home():
    return render_template("index.html")


@web_bp.route("/login")
def login():
    return render_template("auth/login.html")


@web_bp.route("/register", endpoint="register")
def register():
    return render_template("auth/register.html")


@web_bp.route("/dashboard")
def dashboard():
    current_user_id = session.get('user_id')

    if not current_user_id:
        return redirect(url_for('web.login'))

    user = User.objects(id=current_user_id).first()

    if not user:
        session.pop('user_id', None)
        return redirect(url_for('web.login'))

    return render_template("dashboard/dashboard.html", user_data=user)
