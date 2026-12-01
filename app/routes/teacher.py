import csv
import io
from datetime import datetime

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import asc, desc

from app.extensions import db
from app.models import CampusEvent, ExamSchedule, Notice, Timetable
from app.routes import teacher_required
from app.services.notification_service import notify_students

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")


@teacher_bp.route("/dashboard")
@teacher_required
def dashboard():
    """Render faculty dashboard for teachers to manage timetables, notices, and exams."""
    today_name = datetime.now().strftime("%A")
    today_date = datetime.now().date()
    dept = current_user.department

    dept_timetable_count = Timetable.query.filter(Timetable.department == dept).count()
    dept_exams_count = ExamSchedule.query.filter(ExamSchedule.department == dept).count()
    my_notices_count = Notice.query.filter_by(created_by=current_user.id).count()
    total_notices_count = Notice.query.count()

    today_dept_classes = (
        Timetable.query.filter(
            Timetable.department == dept,
            Timetable.day == today_name,
        )
        .order_by(asc(Timetable.semester), asc(Timetable.start_time))
        .all()
    )

    upcoming_dept_exams = (
        ExamSchedule.query.filter(
            ExamSchedule.department == dept,
            ExamSchedule.exam_date >= today_date,
        )
        .order_by(asc(ExamSchedule.exam_date))
        .limit(5)
        .all()
    )

    recent_notices = Notice.query.order_by(desc(Notice.created_at)).limit(5).all()
    upcoming_events_count = CampusEvent.query.count()

    return render_template(
        "teacher/dashboard.html",
        today_name=today_name,
        today_date=today_date,
        dept_timetable_count=dept_timetable_count,
        dept_exams_count=dept_exams_count,
        my_notices_count=my_notices_count,
        total_notices_count=total_notices_count,
        upcoming_events_count=upcoming_events_count,
        today_dept_classes=today_dept_classes,
        upcoming_dept_exams=upcoming_dept_exams,
        recent_notices=recent_notices,
    )


# ---------------------------------------------------------------------------
# Timetable Management & In-Memory CSV Upload
# ---------------------------------------------------------------------------
@teacher_bp.route("/timetable", methods=["GET", "POST"])
@teacher_required
def manage_timetable():
    """Allow teachers to add single timetable slots or upload a CSV timetable."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    days = current_app.config["DAYS_OF_WEEK"]

    if request.method == "POST":
        action = request.form.get("action", "add_single")

        if action == "upload_csv":
            csv_file = request.files.get("csv_file")
            if not csv_file or not csv_file.filename:
                flash("Please select a CSV file to upload.", "danger")
                return redirect(url_for("teacher.manage_timetable"))

            if not csv_file.filename.lower().endswith(".csv"):
                flash("Only .csv files are supported for timetable upload.", "danger")
                return redirect(url_for("teacher.manage_timetable"))

            try:
                raw_bytes = csv_file.read()
                decoded = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                flash("Unable to read CSV file. Please save it using UTF-8 encoding.", "danger")
                return redirect(url_for("teacher.manage_timetable"))

            reader = csv.DictReader(io.StringIO(decoded))
            required_cols = {
                "department",
                "semester",
                "day",
                "subject",
                "start_time",
                "end_time",
                "room",
            }
            if not reader.fieldnames:
                flash("CSV file is empty or missing headers.", "danger")
                return redirect(url_for("teacher.manage_timetable"))

            normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
            if not required_cols.issubset(normalized_headers):
                missing = ", ".join(sorted(required_cols - normalized_headers))
                flash(f"CSV missing required columns: {missing}", "danger")
                return redirect(url_for("teacher.manage_timetable"))

            added = 0
            skipped = 0
            for row in reader:
                clean = {
                    (k.strip().lower() if k else ""): (v.strip() if v else "")
                    for k, v in row.items()
                }
                department = clean.get("department") or current_user.department
                day = clean.get("day", "").capitalize()
                subject = clean.get("subject", "")
                start_time = clean.get("start_time", "")
                end_time = clean.get("end_time", "")
                room = clean.get("room", "")
                sem_raw = clean.get("semester", "")

                try:
                    semester = int(sem_raw)
                    if not (1 <= semester <= 8):
                        raise ValueError
                except ValueError:
                    skipped += 1
                    continue

                if day not in days or not all([department, subject, start_time, end_time, room]):
                    skipped += 1
                    continue

                db.session.add(
                    Timetable(
                        department=department,
                        semester=semester,
                        day=day,
                        subject=subject,
                        start_time=start_time,
                        end_time=end_time,
                        room=room,
                    )
                )
                added += 1

            db.session.commit()
            flash(
                f"Timetable upload complete: {added} slot(s) added"
                + (f", {skipped} row(s) skipped." if skipped else "."),
                "success" if added else "warning",
            )
            return redirect(url_for("teacher.manage_timetable"))

        # Single slot creation
        department = request.form.get("department", "").strip()
        semester_raw = request.form.get("semester", "").strip()
        day = request.form.get("day", "").strip()
        subject = request.form.get("subject", "").strip()
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()
        room = request.form.get("room", "").strip()

        if not all([department, semester_raw, day, subject, start_time, end_time, room]):
            flash("All timetable fields are required.", "danger")
            return redirect(url_for("teacher.manage_timetable"))

        try:
            semester = int(semester_raw)
            if not 1 <= semester <= 8:
                raise ValueError
        except ValueError:
            flash("Semester must be between 1 and 8.", "danger")
            return redirect(url_for("teacher.manage_timetable"))

        db.session.add(
            Timetable(
                department=department,
                semester=semester,
                day=day,
                subject=subject,
                start_time=start_time,
                end_time=end_time,
                room=room,
            )
        )
        db.session.commit()
        flash("Timetable slot added successfully.", "success")
        return redirect(url_for("teacher.manage_timetable"))

    dept_filter = request.args.get("department", current_user.department).strip()
    query = Timetable.query
    if dept_filter and dept_filter != "All":
        query = query.filter(Timetable.department == dept_filter)

    entries = query.order_by(
        asc(Timetable.semester),
        asc(Timetable.day),
        asc(Timetable.start_time),
    ).all()

    return render_template(
        "teacher/manage_timetable.html",
        entries=entries,
        departments=departments,
        days=days,
        dept_filter=dept_filter,
    )


@teacher_bp.route("/timetable/sample-csv")
@teacher_required
def download_sample_timetable_csv():
    """Stream a ready-to-edit CSV timetable template directly from memory."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["department", "semester", "day", "subject", "start_time", "end_time", "room"]
    )
    writer.writerow(
        [
            current_user.department or "Computer Science",
            5,
            "Monday",
            "Machine Learning (CS506)",
            "09:00 AM",
            "10:00 AM",
            "CS-305",
        ]
    )
    writer.writerow(
        [
            current_user.department or "Computer Science",
            5,
            "Tuesday",
            "Cloud Computing Lab",
            "11:30 AM",
            "01:30 PM",
            "Lab-2",
        ]
    )
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=timetable_upload_template.csv"
        },
    )


@teacher_bp.route("/timetable/<int:entry_id>/edit", methods=["POST"])
@teacher_required
def edit_timetable(entry_id: int):
    """Update a timetable slot."""
    entry = db.get_or_404(Timetable, entry_id)
    department = request.form.get("department", "").strip()
    semester_raw = request.form.get("semester", "").strip()
    day = request.form.get("day", "").strip()
    subject = request.form.get("subject", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    room = request.form.get("room", "").strip()

    if not all([department, semester_raw, day, subject, start_time, end_time, room]):
        flash("All timetable fields are required.", "danger")
        return redirect(url_for("teacher.manage_timetable"))

    try:
        semester = int(semester_raw)
        if not 1 <= semester <= 8:
            raise ValueError
    except ValueError:
        flash("Semester must be between 1 and 8.", "danger")
        return redirect(url_for("teacher.manage_timetable"))

    entry.department = department
    entry.semester = semester
    entry.day = day
    entry.subject = subject
    entry.start_time = start_time
    entry.end_time = end_time
    entry.room = room
    db.session.commit()
    flash("Timetable slot updated.", "success")
    return redirect(url_for("teacher.manage_timetable"))


@teacher_bp.route("/timetable/<int:entry_id>/delete", methods=["POST"])
@teacher_required
def delete_timetable(entry_id: int):
    """Delete a timetable slot."""
    entry = db.get_or_404(Timetable, entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash("Timetable slot removed.", "info")
    return redirect(url_for("teacher.manage_timetable"))


# ---------------------------------------------------------------------------
# Notification / Notice Publishing
# ---------------------------------------------------------------------------
@teacher_bp.route("/notices", methods=["GET", "POST"])
@teacher_required
def manage_notices():
    """Allow teachers to publish, edit, and remove college notices."""
    categories = current_app.config["NOTICE_CATEGORIES"]

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Academic").strip()

        if not title or not description:
            flash("Notification title and description are required.", "danger")
            return redirect(url_for("teacher.manage_notices"))

        notice = Notice(
            title=title,
            description=description,
            category=category,
            created_by=current_user.id,
        )
        db.session.add(notice)
        notify_students(
            title=f"New Notice ({category}): {title}",
            message=description[:180],
            category="Notice",
            link=url_for("notices.view_notices"),
        )
        db.session.commit()
        flash("Notification published to student portal.", "success")
        return redirect(url_for("teacher.manage_notices"))

    notices = Notice.query.order_by(desc(Notice.created_at)).all()
    return render_template(
        "teacher/manage_notices.html",
        notices=notices,
        categories=categories,
    )


@teacher_bp.route("/notices/<int:notice_id>/edit", methods=["POST"])
@teacher_required
def edit_notice(notice_id: int):
    """Edit an existing notice."""
    notice = db.get_or_404(Notice, notice_id)
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "Academic").strip()

    if not title or not description:
        flash("Notification title and description are required.", "danger")
        return redirect(url_for("teacher.manage_notices"))

    notice.title = title
    notice.description = description
    notice.category = category
    db.session.commit()
    flash("Notification updated.", "success")
    return redirect(url_for("teacher.manage_notices"))


@teacher_bp.route("/notices/<int:notice_id>/delete", methods=["POST"])
@teacher_required
def delete_notice(notice_id: int):
    """Delete a notice."""
    notice = db.get_or_404(Notice, notice_id)
    db.session.delete(notice)
    db.session.commit()
    flash("Notification deleted.", "info")
    return redirect(url_for("teacher.manage_notices"))


# ---------------------------------------------------------------------------
# Examination Scheduling
# ---------------------------------------------------------------------------
@teacher_bp.route("/exams", methods=["GET", "POST"])
@teacher_required
def manage_exams():
    """Allow teachers to schedule, edit, and delete examinations."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        exam_date_raw = request.form.get("exam_date", "").strip()
        exam_time = request.form.get("exam_time", "").strip()
        department = request.form.get("department", "").strip()
        semester_raw = request.form.get("semester", "").strip()
        room = request.form.get("room", "").strip()

        if not all([subject, exam_date_raw, exam_time, department, semester_raw, room]):
            flash("All examination fields are required.", "danger")
            return redirect(url_for("teacher.manage_exams"))

        try:
            exam_date = datetime.strptime(exam_date_raw, "%Y-%m-%d").date()
            semester = int(semester_raw)
            if not 1 <= semester <= 8:
                raise ValueError
        except ValueError:
            flash("Invalid exam date or semester.", "danger")
            return redirect(url_for("teacher.manage_exams"))

        db.session.add(
            ExamSchedule(
                subject=subject,
                exam_date=exam_date,
                exam_time=exam_time,
                department=department,
                semester=semester,
                room=room,
            )
        )
        notify_students(
            title=f"Exam Scheduled: {subject}",
            message=f"{exam_date.strftime('%d %b %Y')} ({exam_time}) | Room {room}",
            category="Exam",
            department=department,
            semester=semester,
            link=url_for("exams.view_exams"),
        )
        db.session.commit()
        flash("Examination scheduled successfully.", "success")
        return redirect(url_for("teacher.manage_exams"))

    dept_filter = request.args.get("department", current_user.department).strip()
    query = ExamSchedule.query
    if dept_filter and dept_filter != "All":
        query = query.filter(ExamSchedule.department == dept_filter)

    exams = query.order_by(
        asc(ExamSchedule.exam_date), asc(ExamSchedule.exam_time)
    ).all()
    today_date = datetime.now().date()

    return render_template(
        "teacher/manage_exams.html",
        exams=exams,
        departments=departments,
        dept_filter=dept_filter,
        today_date=today_date,
    )


@teacher_bp.route("/exams/<int:exam_id>/edit", methods=["POST"])
@teacher_required
def edit_exam(exam_id: int):
    """Update an examination schedule."""
    exam = db.get_or_404(ExamSchedule, exam_id)
    subject = request.form.get("subject", "").strip()
    exam_date_raw = request.form.get("exam_date", "").strip()
    exam_time = request.form.get("exam_time", "").strip()
    department = request.form.get("department", "").strip()
    semester_raw = request.form.get("semester", "").strip()
    room = request.form.get("room", "").strip()

    if not all([subject, exam_date_raw, exam_time, department, semester_raw, room]):
        flash("All examination fields are required.", "danger")
        return redirect(url_for("teacher.manage_exams"))

    try:
        exam_date = datetime.strptime(exam_date_raw, "%Y-%m-%d").date()
        semester = int(semester_raw)
        if not 1 <= semester <= 8:
            raise ValueError
    except ValueError:
        flash("Invalid exam date or semester.", "danger")
        return redirect(url_for("teacher.manage_exams"))

    exam.subject = subject
    exam.exam_date = exam_date
    exam.exam_time = exam_time
    exam.department = department
    exam.semester = semester
    exam.room = room
    db.session.commit()
    flash("Examination schedule updated.", "success")
    return redirect(url_for("teacher.manage_exams"))


@teacher_bp.route("/exams/<int:exam_id>/delete", methods=["POST"])
@teacher_required
def delete_exam(exam_id: int):
    """Delete an examination schedule."""
    exam = db.get_or_404(ExamSchedule, exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash("Examination schedule removed.", "info")
    return redirect(url_for("teacher.manage_exams"))
