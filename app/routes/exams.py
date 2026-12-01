from datetime import datetime

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import asc

from app.models import ExamSchedule

exams_bp = Blueprint("exams", __name__)


@exams_bp.route("/exams")
@exams_bp.route("/student/exams")
@login_required
def view_exams():
    """Display examination schedule with countdowns and department/semester filters."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    selected_dept = request.args.get(
        "department",
        current_user.department if not current_user.is_admin else "",
    ).strip()
    selected_sem_raw = request.args.get(
        "semester",
        str(current_user.semester) if current_user.semester else "",
    ).strip()
    search_query = request.args.get("q", "").strip()

    query = ExamSchedule.query
    if selected_dept:
        query = query.filter(ExamSchedule.department == selected_dept)
    if selected_sem_raw:
        try:
            selected_sem = int(selected_sem_raw)
            query = query.filter(ExamSchedule.semester == selected_sem)
        except ValueError:
            selected_sem = None
    else:
        selected_sem = None

    if search_query:
        query = query.filter(ExamSchedule.subject.ilike(f"%{search_query}%"))

    exams = query.order_by(asc(ExamSchedule.exam_date), asc(ExamSchedule.exam_time)).all()
    today_date = datetime.now().date()
    upcoming_list = [exam for exam in exams if exam.exam_date >= today_date]
    next_exam = upcoming_list[0] if upcoming_list else None

    return render_template(
        "student/exam_schedule.html",
        exams=exams,
        next_exam=next_exam,
        departments=departments,
        selected_dept=selected_dept,
        selected_sem=selected_sem,
        search_query=search_query,
        today_date=today_date,
    )
