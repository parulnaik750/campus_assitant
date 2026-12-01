from datetime import datetime

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import asc

from app.models import Timetable

timetable_bp = Blueprint("timetable", __name__)


@timetable_bp.route("/timetable")
@timetable_bp.route("/student/timetable")
@login_required
def view_timetable():
    """Display class timetable in weekly card grid and table views with filters."""
    days = current_app.config["DAYS_OF_WEEK"]
    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    today_name = datetime.now().strftime("%A")

    selected_day = request.args.get("day", "All").strip()
    selected_dept = request.args.get(
        "department",
        current_user.department if not current_user.is_admin else "",
    ).strip()
    selected_sem_raw = request.args.get(
        "semester",
        str(current_user.semester) if current_user.semester else "",
    ).strip()

    query = Timetable.query
    if selected_dept:
        query = query.filter(Timetable.department == selected_dept)
    if selected_sem_raw:
        try:
            selected_sem = int(selected_sem_raw)
            query = query.filter(Timetable.semester == selected_sem)
        except ValueError:
            selected_sem = None
    else:
        selected_sem = None

    if selected_day and selected_day != "All":
        query = query.filter(Timetable.day == selected_day)

    entries = query.order_by(asc(Timetable.start_time)).all()

    day_order = {day_name: idx for idx, day_name in enumerate(days)}
    entries.sort(key=lambda item: (day_order.get(item.day, 99), item.start_time))

    grouped_timetable: dict[str, list[Timetable]] = {d: [] for d in days}
    for item in entries:
        grouped_timetable.setdefault(item.day, []).append(item)

    if selected_day and selected_day != "All":
        grouped_timetable = {
            k: v for k, v in grouped_timetable.items() if k == selected_day
        }
    else:
        grouped_timetable = {k: v for k, v in grouped_timetable.items() if v}

    return render_template(
        "student/timetable.html",
        entries=entries,
        grouped_timetable=grouped_timetable,
        days=days,
        departments=departments,
        selected_day=selected_day,
        selected_dept=selected_dept,
        selected_sem=selected_sem,
        today_name=today_name,
    )
