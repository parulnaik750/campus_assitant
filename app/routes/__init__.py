from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user


def is_safe_url(target: str | None) -> bool:
    """Validate that a redirect target stays on the same host."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def admin_required(view_func):
    """Ensure the authenticated user has administrator role."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("Please log in as an administrator to continue.", "warning")
            return redirect(url_for("auth.login", role="admin", next=request.path))
        if not current_user.is_admin:
            return (
                render_template(
                    "errors/500.html",
                    error_code=403,
                    error_title="Access Denied (403)",
                    error_message="You do not have administrator permissions to access this section.",
                ),
                403,
            )
        return view_func(*args, **kwargs)

    return wrapped_view


def teacher_required(view_func):
    """Ensure the authenticated user is a teacher (or administrator)."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("Please log in as a teacher to continue.", "warning")
            return redirect(url_for("auth.login", role="teacher", next=request.path))
        if not current_user.is_staff:
            return (
                render_template(
                    "errors/500.html",
                    error_code=403,
                    error_title="Access Denied (403)",
                    error_message="Only teachers and administrators can access the Faculty Portal.",
                ),
                403,
            )
        return view_func(*args, **kwargs)

    return wrapped_view


def register_blueprints(app) -> None:
    """Register all application blueprints."""
    from app.routes.admin import admin_bp
    from app.routes.assignments import assignments_bp
    from app.routes.attendance import attendance_bp
    from app.routes.auth import auth_bp
    from app.routes.campus_map import campus_map_bp
    from app.routes.chatbot import chatbot_bp
    from app.routes.events import events_bp
    from app.routes.exams import exams_bp
    from app.routes.feedback import feedback_bp
    from app.routes.helpdesk import helpdesk_bp
    from app.routes.library import library_bp
    from app.routes.lost_found import lost_found_bp
    from app.routes.notices import notices_bp
    from app.routes.notifications import notifications_bp
    from app.routes.placements import placements_bp
    from app.routes.search import search_bp
    from app.routes.student import student_bp
    from app.routes.study import study_bp
    from app.routes.teacher import teacher_bp
    from app.routes.timetable import timetable_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(timetable_bp)
    app.register_blueprint(notices_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(exams_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(study_bp)
    app.register_blueprint(lost_found_bp)
    app.register_blueprint(placements_bp)
    app.register_blueprint(feedback_bp)
    app.register_blueprint(assignments_bp)
    app.register_blueprint(library_bp)
    app.register_blueprint(helpdesk_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(campus_map_bp)
