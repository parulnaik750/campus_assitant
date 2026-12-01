from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import asc, desc

from app.extensions import db
from app.models import Attendance, AttendanceRecord, User
from app.routes import admin_required, teacher_required

attendance_bp = Blueprint("attendance", __name__)


def _sync_attendance_totals(attendance: Attendance) -> None:
    """Recalculate Attendance summary counts from its AttendanceRecord entries."""
    records = AttendanceRecord.query.filter_by(attendance_id=attendance.id).all()
    if records:
        attendance.total_classes = len(records)
        attendance.attended_classes = sum(1 for r in records if r.status == "Present")


@attendance_bp.route("/attendance")
@attendance_bp.route("/student/attendance")
@login_required
def view_attendance():
    """Display subject-wise and overall attendance with progress bars and warnings."""
    if current_user.is_admin:
        return redirect(url_for("attendance.manage_attendance"))
    if current_user.is_teacher:
        return redirect(url_for("attendance.teacher_manage_attendance"))

    records = (
        Attendance.query.filter_by(student_id=current_user.id)
        .order_by(asc(Attendance.subject))
        .all()
    )

    total_classes = sum(item.total_classes for item in records)
    total_attended = sum(item.attended_classes for item in records)
    overall_pct = round((total_attended / total_classes) * 100.0, 1) if total_classes > 0 else 0.0
    low_subjects = [item for item in records if item.is_low]

    recent_logs = (
        AttendanceRecord.query.filter_by(student_id=current_user.id)
        .order_by(desc(AttendanceRecord.date), desc(AttendanceRecord.created_at))
        .limit(15)
        .all()
    )

    return render_template(
        "student/attendance.html",
        records=records,
        total_classes=total_classes,
        total_attended=total_attended,
        overall_pct=overall_pct,
        low_subjects=low_subjects,
        recent_logs=recent_logs,
    )


def _handle_manage_attendance(redirect_endpoint: str):
    """Shared handler for admin and teacher attendance management."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        action = request.form.get("action", "mark_record")

        if action == "mark_record":
            student_id_raw = request.form.get("student_id", "").strip()
            subject = request.form.get("subject", "").strip()
            date_raw = request.form.get("date", "").strip()
            status = request.form.get("status", "Present").strip()
            remarks = request.form.get("remarks", "").strip()

            if status not in {"Present", "Absent"}:
                status = "Present"

            try:
                student_id = int(student_id_raw)
                record_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
            except ValueError:
                flash("Please select a valid student and date.", "danger")
                return redirect(url_for(redirect_endpoint))

            student = db.session.get(User, student_id)
            if not student or student.role != "student":
                flash("Selected student account was not found.", "danger")
                return redirect(url_for(redirect_endpoint))

            if not subject:
                flash("Subject name is required.", "danger")
                return redirect(url_for(redirect_endpoint))

            attendance = Attendance.query.filter_by(
                student_id=student.id,
                subject=subject,
            ).first()
            if not attendance:
                attendance = Attendance(
                    student_id=student.id,
                    department=student.department,
                    semester=student.semester or 1,
                    subject=subject,
                    total_classes=0,
                    attended_classes=0,
                )
                db.session.add(attendance)
                db.session.flush()

            rec = AttendanceRecord(
                attendance_id=attendance.id,
                student_id=student.id,
                date=record_date,
                status=status,
                remarks=remarks or None,
                marked_by=current_user.id,
            )
            db.session.add(rec)
            attendance.total_classes += 1
            if status == "Present":
                attendance.attended_classes += 1

            db.session.commit()
            flash(f"Marked {status} for {student.name} in {subject}.", "success")
            return redirect(url_for(redirect_endpoint))

        if action == "update_summary":
            attendance_id_raw = request.form.get("attendance_id", "").strip()
            total_raw = request.form.get("total_classes", "").strip()
            attended_raw = request.form.get("attended_classes", "").strip()

            try:
                attendance_id = int(attendance_id_raw)
                total_classes = int(total_raw)
                attended_classes = int(attended_raw)
                if total_classes < 0 or attended_classes < 0 or attended_classes > total_classes:
                    raise ValueError
            except ValueError:
                flash("Attended classes must be between 0 and total classes.", "danger")
                return redirect(url_for(redirect_endpoint))

            attendance = db.get_or_404(Attendance, attendance_id)
            attendance.total_classes = total_classes
            attendance.attended_classes = attended_classes
            db.session.commit()
            flash("Attendance record updated.", "success")
            return redirect(url_for(redirect_endpoint))

        if action == "delete_summary":
            attendance_id_raw = request.form.get("attendance_id", "").strip()
            try:
                attendance = db.get_or_404(Attendance, int(attendance_id_raw))
            except ValueError:
                flash("Invalid attendance record.", "danger")
                return redirect(url_for(redirect_endpoint))
            db.session.delete(attendance)
            db.session.commit()
            flash("Attendance entry removed.", "info")
            return redirect(url_for(redirect_endpoint))

    dept_filter = request.args.get("department", "").strip()
    sem_raw = request.args.get("semester", "").strip()
    subject_filter = request.args.get("subject", "").strip()

    query = Attendance.query
    if dept_filter:
        query = query.filter(Attendance.department == dept_filter)
    if sem_raw:
        try:
            sem_filter = int(sem_raw)
            query = query.filter(Attendance.semester == sem_filter)
        except ValueError:
            sem_filter = None
    else:
        sem_filter = None

    if subject_filter:
        query = query.filter(Attendance.subject.ilike(f"%{subject_filter}%"))

    entries = query.order_by(
        asc(Attendance.department), asc(Attendance.semester), asc(Attendance.subject)
    ).all()

    students = User.query.filter_by(role="student").order_by(asc(User.name)).all()
    recent_records = (
        AttendanceRecord.query.order_by(desc(AttendanceRecord.date), desc(AttendanceRecord.created_at))
        .limit(20)
        .all()
    )
    today_str = datetime.now().strftime("%Y-%m-%d")

    return render_template(
        "admin/manage_attendance.html",
        entries=entries,
        students=students,
        recent_records=recent_records,
        departments=departments,
        dept_filter=dept_filter,
        sem_filter=sem_filter,
        subject_filter=subject_filter,
        today_str=today_str,
        post_endpoint=redirect_endpoint,
    )


@attendance_bp.route("/admin/attendance", methods=["GET", "POST"])
@admin_required
def manage_attendance():
    """Admin attendance management console."""
    return _handle_manage_attendance("attendance.manage_attendance")


@attendance_bp.route("/teacher/attendance", methods=["GET", "POST"])
@teacher_required
def teacher_manage_attendance():
    """Teacher attendance management console."""
    return _handle_manage_attendance("attendance.teacher_manage_attendance")
