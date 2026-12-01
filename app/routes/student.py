from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import asc, desc

from app.extensions import db
from app.models import (
    Assignment,
    Attendance,
    Book,
    CampusEvent,
    ExamSchedule,
    Internship,
    LostFoundItem,
    Notice,
    Placement,
    SupportTicket,
    Timetable,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@login_required
def dashboard():
    """Render personalized student dashboard with academic & smart campus cards."""
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))
    if current_user.is_teacher:
        return redirect(url_for("teacher.dashboard"))

    today_name = datetime.now().strftime("%A")
    today_date = datetime.now().date()
    now_utc = datetime.now(timezone.utc)

    today_classes = (
        Timetable.query.filter(
            Timetable.department == current_user.department,
            Timetable.semester == current_user.semester,
            Timetable.day == today_name,
        )
        .order_by(asc(Timetable.start_time))
        .all()
    )

    total_weekly_classes = Timetable.query.filter(
        Timetable.department == current_user.department,
        Timetable.semester == current_user.semester,
    ).count()

    upcoming_exams = (
        ExamSchedule.query.filter(
            ExamSchedule.department == current_user.department,
            ExamSchedule.semester == current_user.semester,
            ExamSchedule.exam_date >= today_date,
        )
        .order_by(asc(ExamSchedule.exam_date))
        .limit(5)
        .all()
    )
    next_exam = upcoming_exams[0] if upcoming_exams else None
    latest_notices = Notice.query.order_by(desc(Notice.created_at)).limit(5).all()
    upcoming_events = (
        CampusEvent.query.filter(CampusEvent.event_date >= now_utc)
        .order_by(asc(CampusEvent.event_date))
        .limit(4)
        .all()
    )

    # Smart Campus Module Summary Metrics
    att_rows = Attendance.query.filter_by(student_id=current_user.id).all()
    att_total = sum(a.total_classes for a in att_rows)
    att_attended = sum(a.attended_classes for a in att_rows)
    attendance_pct = round((att_attended / att_total) * 100.0, 1) if att_total > 0 else 0.0
    low_attendance_count = sum(1 for a in att_rows if a.is_low)

    open_lost_found_count = LostFoundItem.query.filter_by(status="Open").count()
    active_opportunities_count = (
        Placement.query.filter(Placement.deadline >= today_date).count()
        + Internship.query.filter(Internship.deadline >= today_date).count()
    )
    assignments_count = Assignment.query.filter(
        Assignment.department == current_user.department,
        Assignment.semester == (current_user.semester or 5),
    ).count()
    available_books_count = Book.query.filter(Book.available_copies > 0).count()
    open_tickets_count = SupportTicket.query.filter(
        SupportTicket.user_id == current_user.id,
        SupportTicket.status != "Resolved",
    ).count()

    return render_template(
        "student/dashboard.html",
        today_name=today_name,
        today_date=today_date,
        today_classes=today_classes,
        total_weekly_classes=total_weekly_classes,
        upcoming_exams=upcoming_exams,
        next_exam=next_exam,
        latest_notices=latest_notices,
        upcoming_events=upcoming_events,
        attendance_pct=attendance_pct,
        attendance_total=att_total,
        low_attendance_count=low_attendance_count,
        open_lost_found_count=open_lost_found_count,
        active_opportunities_count=active_opportunities_count,
        assignments_count=assignments_count,
        available_books_count=available_books_count,
        open_tickets_count=open_tickets_count,
    )


@student_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update student/staff profile details and password."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            name = request.form.get("name", "").strip()
            department = request.form.get("department", "").strip()
            semester_raw = request.form.get("semester", "").strip()

            if len(name) < 2:
                flash("Name must be at least 2 characters.", "danger")
                return redirect(url_for("student.profile"))

            current_user.name = name
            if department:
                current_user.department = department
            if current_user.role == "student" and semester_raw:
                try:
                    sem = int(semester_raw)
                    if 1 <= sem <= 8:
                        current_user.semester = sem
                    else:
                        flash("Semester must be between 1 and 8.", "danger")
                        return redirect(url_for("student.profile"))
                except ValueError:
                    flash("Invalid semester value.", "danger")
                    return redirect(url_for("student.profile"))

            db.session.commit()
            flash("Your profile has been updated.", "success")
            return redirect(url_for("student.profile"))

        if action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("student.profile"))
            if len(new_pw) < 8:
                flash("New password must be at least 8 characters long.", "danger")
                return redirect(url_for("student.profile"))
            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("student.profile"))

            current_user.set_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("student.profile"))

    return render_template("student/profile.html", departments=departments)
