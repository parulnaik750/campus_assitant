from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import asc, desc

from app.extensions import db
from app.models import Assignment, AssignmentSubmission
from app.routes import admin_required, teacher_required
from app.services.notification_service import notify_students, notify_user
from app.services.storage_service import (
    ALLOWED_ASSIGNMENT_EXTENSIONS,
    is_cloud_storage_configured,
    upload_to_cloud,
)

assignments_bp = Blueprint("assignments", __name__)


@assignments_bp.route("/assignments", methods=["GET", "POST"])
@assignments_bp.route("/student/assignments", methods=["GET", "POST"])
@login_required
def view_assignments():
    """Student assignment list and submission upload workflow."""
    if current_user.is_admin:
        return redirect(url_for("assignments.manage_assignments"))
    if current_user.is_teacher:
        return redirect(url_for("assignments.teacher_manage_assignments"))

    if request.method == "POST":
        assignment_id_raw = request.form.get("assignment_id", "").strip()
        notes = request.form.get("notes", "").strip()
        external_url = request.form.get("file_url", "").strip()

        try:
            assignment = db.get_or_404(Assignment, int(assignment_id_raw))
        except ValueError:
            flash("Invalid assignment selected.", "danger")
            return redirect(url_for("assignments.view_assignments"))

        uploaded_file = request.files.get("submission_file")
        cloud_url, upload_note = upload_to_cloud(
            uploaded_file,
            folder="smart_campus/assignments",
            allowed_extensions=ALLOWED_ASSIGNMENT_EXTENSIONS,
        )
        final_url = cloud_url or (external_url if external_url.startswith("http") else None)
        file_name = uploaded_file.filename.strip() if uploaded_file and uploaded_file.filename else None

        if not final_url and not notes and not file_name:
            flash("Please upload a file, provide a cloud link, or enter submission notes.", "danger")
            return redirect(url_for("assignments.view_assignments"))

        existing = AssignmentSubmission.query.filter_by(
            assignment_id=assignment.id,
            student_id=current_user.id,
        ).first()

        if existing:
            if final_url:
                existing.file_url = final_url
            if file_name:
                existing.file_name = file_name
            if notes:
                existing.notes = notes
            existing.submitted_at = datetime.now(timezone.utc)
            existing.status = "Submitted"
        else:
            db.session.add(
                AssignmentSubmission(
                    assignment_id=assignment.id,
                    student_id=current_user.id,
                    file_url=final_url,
                    file_name=file_name,
                    notes=notes or None,
                    status="Submitted",
                )
            )

        db.session.commit()
        flash(f"Assignment '{assignment.title}' submitted successfully.", "success")
        if upload_note:
            flash(upload_note, "info")
        return redirect(url_for("assignments.view_assignments"))

    assignments = (
        Assignment.query.filter(
            Assignment.department == current_user.department,
            Assignment.semester == (current_user.semester or 5),
        )
        .order_by(asc(Assignment.due_date))
        .all()
    )
    submissions_map = {
        sub.assignment_id: sub
        for sub in AssignmentSubmission.query.filter_by(student_id=current_user.id).all()
    }
    now_naive_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    overdue_ids = {
        item.id
        for item in assignments
        if item.due_date
        and (
            item.due_date.astimezone(timezone.utc).replace(tzinfo=None)
            if item.due_date.tzinfo
            else item.due_date
        )
        < now_naive_utc
    }

    return render_template(
        "student/assignments.html",
        assignments=assignments,
        submissions_map=submissions_map,
        overdue_ids=overdue_ids,
        cloud_enabled=is_cloud_storage_configured(),
    )


def _handle_manage_assignments(endpoint_name: str):
    """Shared assignment creation, update, deletion, and grading handler."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        action = request.form.get("action", "create_assignment")

        if action == "create_assignment":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            department = request.form.get("department", "").strip()
            semester_raw = request.form.get("semester", "").strip()
            subject = request.form.get("subject", "").strip()
            due_date_raw = request.form.get("due_date", "").strip()
            max_marks_raw = request.form.get("max_marks", "100").strip()

            if not all([title, description, department, semester_raw, subject, due_date_raw]):
                flash("All assignment fields are required.", "danger")
                return redirect(url_for(endpoint_name))

            try:
                semester = int(semester_raw)
                max_marks = int(max_marks_raw)
                due_dt = datetime.fromisoformat(due_date_raw)
                if due_dt.tzinfo is None:
                    due_dt = due_dt.replace(tzinfo=timezone.utc)
            except ValueError:
                flash("Invalid semester, marks, or due date.", "danger")
                return redirect(url_for(endpoint_name))

            assignment = Assignment(
                title=title,
                description=description,
                department=department,
                semester=semester,
                subject=subject,
                due_date=due_dt,
                max_marks=max_marks,
                created_by=current_user.id,
            )
            db.session.add(assignment)
            notify_students(
                title=f"New Assignment: {title}",
                message=f"Subject: {subject} | Due: {due_dt.strftime('%d %b %Y, %I:%M %p')}",
                category="Assignment",
                department=department,
                semester=semester,
                link=url_for("assignments.view_assignments"),
            )
            db.session.commit()
            flash("Assignment published and students notified.", "success")
            return redirect(url_for(endpoint_name))

        if action == "edit_assignment":
            assignment_id = int(request.form.get("assignment_id", 0))
            assignment = db.get_or_404(Assignment, assignment_id)
            assignment.title = request.form.get("title", assignment.title).strip()
            assignment.description = request.form.get("description", assignment.description).strip()
            assignment.subject = request.form.get("subject", assignment.subject).strip()
            assignment.department = request.form.get("department", assignment.department).strip()
            try:
                assignment.semester = int(request.form.get("semester", assignment.semester))
                assignment.max_marks = int(request.form.get("max_marks", assignment.max_marks))
                due_raw = request.form.get("due_date", "").strip()
                if due_raw:
                    due_dt = datetime.fromisoformat(due_raw)
                    if due_dt.tzinfo is None:
                        due_dt = due_dt.replace(tzinfo=timezone.utc)
                    assignment.due_date = due_dt
            except ValueError:
                flash("Invalid assignment parameters.", "danger")
                return redirect(url_for(endpoint_name))
            db.session.commit()
            flash("Assignment updated.", "success")
            return redirect(url_for(endpoint_name))

        if action == "delete_assignment":
            assignment_id = int(request.form.get("assignment_id", 0))
            assignment = db.get_or_404(Assignment, assignment_id)
            db.session.delete(assignment)
            db.session.commit()
            flash("Assignment deleted.", "info")
            return redirect(url_for(endpoint_name))

        if action == "grade_submission":
            sub_id = int(request.form.get("submission_id", 0))
            sub = db.get_or_404(AssignmentSubmission, sub_id)
            marks_raw = request.form.get("marks", "").strip()
            feedback_text = request.form.get("feedback", "").strip()
            try:
                sub.marks = int(marks_raw) if marks_raw != "" else None
            except ValueError:
                flash("Marks must be a valid integer.", "danger")
                return redirect(url_for(endpoint_name))

            sub.feedback = feedback_text or None
            sub.status = "Graded"
            notify_user(
                user_id=sub.student_id,
                title=f"Assignment Graded: {sub.assignment.title}",
                message=f"Marks: {sub.marks}/{sub.assignment.max_marks}. {feedback_text}",
                category="Assignment",
                link=url_for("assignments.view_assignments"),
            )
            db.session.commit()
            flash("Submission graded successfully.", "success")
            return redirect(url_for(endpoint_name))

    assignments = Assignment.query.order_by(desc(Assignment.created_at)).all()
    submissions = AssignmentSubmission.query.order_by(desc(AssignmentSubmission.submitted_at)).all()

    return render_template(
        "admin/manage_assignments.html",
        assignments=assignments,
        submissions=submissions,
        departments=departments,
        post_endpoint=endpoint_name,
    )


@assignments_bp.route("/admin/assignments", methods=["GET", "POST"])
@admin_required
def manage_assignments():
    """Admin assignment management console."""
    return _handle_manage_assignments("assignments.manage_assignments")


@assignments_bp.route("/teacher/assignments", methods=["GET", "POST"])
@teacher_required
def teacher_manage_assignments():
    """Teacher assignment management console."""
    return _handle_manage_assignments("assignments.teacher_manage_assignments")
