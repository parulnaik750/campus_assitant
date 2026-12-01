import re
from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import asc, desc

from app.extensions import db
from app.models import CampusEvent, Notice, User
from app.routes import is_safe_url

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _dashboard_for_user(user: User) -> str:
    """Return the default dashboard endpoint for a user's role."""
    if user.is_admin:
        return "admin.dashboard"
    if user.is_teacher:
        return "teacher.dashboard"
    return "student.dashboard"


@auth_bp.route("/")
def index():
    """Public campus landing page with live summary highlights."""
    upcoming_events = []
    latest_notices = []
    try:
        if current_app.config.get("DB_CONFIGURED"):
            now = datetime.now(timezone.utc)
            latest_notices = Notice.query.order_by(desc(Notice.created_at)).limit(3).all()
            upcoming_events = (
                CampusEvent.query.filter(CampusEvent.event_date >= now)
                .order_by(asc(CampusEvent.event_date))
                .limit(3)
                .all()
            )
    except Exception:
        db.session.rollback()

    return render_template(
        "index.html",
        latest_notices=latest_notices,
        upcoming_events=upcoming_events,
    )


@auth_bp.route("/login", methods=["GET", "POST"])
@auth_bp.route("/teacher/login", methods=["GET", "POST"])
def login():
    """Authenticate student, teacher, or administrator accounts."""
    if current_user.is_authenticated:
        return redirect(url_for(_dashboard_for_user(current_user)))

    default_role = "teacher" if request.path.endswith("/teacher/login") else "student"
    login_role = request.args.get("role", default_role)
    if login_role not in {"student", "teacher", "admin"}:
        login_role = "student"

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        portal = request.form.get("portal", default_role).strip().lower()
        remember = request.form.get("remember") == "on"
        login_role = portal if portal in {"student", "teacher", "admin"} else "student"

        if not email or not password:
            flash("Please enter both email address and password.", "danger")
            return render_template("login.html", login_role=login_role), 400

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("login.html", login_role=login_role), 401

        if login_role == "admin" and not user.is_admin:
            flash("This account does not have administrator privileges.", "danger")
            return render_template("login.html", login_role="admin"), 403

        if login_role == "teacher" and not user.is_teacher:
            flash("This account is not registered as a teacher/faculty account.", "danger")
            return render_template("login.html", login_role="teacher"), 403

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}!", "success")

        next_page = request.args.get("next")
        if next_page and is_safe_url(next_page):
            return redirect(next_page)

        return redirect(url_for(_dashboard_for_user(user)))

    return render_template("login.html", login_role=login_role)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new student, teacher, or admin account with role authorization."""
    if current_user.is_authenticated:
        return redirect(url_for(_dashboard_for_user(current_user)))

    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    admin_exists = False
    try:
        if current_app.config.get("DB_CONFIGURED"):
            admin_exists = User.query.filter_by(role="admin").count() > 0
    except Exception:
        db.session.rollback()

    if request.method == "POST":
        role = request.form.get("role", "student").strip().lower()
        if role not in {"student", "teacher", "admin"}:
            role = "student"

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        roll_number = request.form.get("roll_number", "").strip().upper()
        department = request.form.get("department", "").strip()
        semester_raw = request.form.get("semester", "").strip()
        auth_code = request.form.get("auth_code", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if len(name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not EMAIL_REGEX.match(email):
            errors.append("Please enter a valid email address.")

        semester = None
        if role == "student":
            if len(roll_number) < 3:
                errors.append("Please enter a valid roll number.")
            if not department:
                errors.append("Please select your department.")
            try:
                semester = int(semester_raw)
                if semester < 1 or semester > 8:
                    errors.append("Semester must be between 1 and 8.")
            except ValueError:
                errors.append("Please select a valid semester.")
        elif role == "teacher":
            if not department:
                errors.append("Please select your teaching department.")
            expected_teacher_code = current_app.config.get("TEACHER_REGISTRATION_CODE", "")
            if expected_teacher_code and auth_code != expected_teacher_code:
                errors.append("Invalid Teacher Authorization Code.")
            elif not expected_teacher_code and admin_exists:
                errors.append(
                    "Teacher self-registration is disabled until TEACHER_REGISTRATION_CODE is set or an Admin creates your account."
                )
        elif role == "admin":
            department = department or "Administration"
            expected_admin_code = current_app.config.get("ADMIN_REGISTRATION_CODE", "")
            # Allow first-admin bootstrap only if no admin exists yet; otherwise verify ADMIN_REGISTRATION_CODE
            if admin_exists:
                if not expected_admin_code:
                    errors.append(
                        "Admin registration requires ADMIN_REGISTRATION_CODE to be configured by your institution."
                    )
                elif auth_code != expected_admin_code:
                    errors.append("Invalid Admin Authorization Code.")

        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        if not errors:
            if User.query.filter_by(email=email).first():
                errors.append("An account with this email already exists.")
            if roll_number and User.query.filter_by(roll_number=roll_number).first():
                errors.append("This roll number / ID is already registered.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "register.html",
                    departments=departments,
                    form_data=request.form,
                    admin_exists=admin_exists,
                ),
                400,
            )

        user = User(
            name=name,
            email=email,
            roll_number=roll_number or None,
            department=department or "Administration",
            semester=semester,
            role=role,
        )
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash(f"{role.capitalize()} registration successful! You can now sign in.", "success")
        return redirect(url_for("auth.login", role=role))

    return render_template(
        "register.html",
        departments=departments,
        form_data={},
        admin_exists=admin_exists,
    )


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    """Log out the current user and clear session."""
    logout_user()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))
