from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc

from app.extensions import db
from app.models import SupportTicket, TicketResponse
from app.routes import admin_required
from app.services.notification_service import notify_user

helpdesk_bp = Blueprint("helpdesk", __name__)

TICKET_CATEGORIES = [
    "Academic",
    "Examination",
    "Fee & Scholarship",
    "Hostel & Transport",
    "IT & Wi-Fi",
    "Other",
]
TICKET_STATUSES = ["Open", "In Progress", "Resolved"]


@helpdesk_bp.route("/helpdesk", methods=["GET", "POST"])
@helpdesk_bp.route("/student/helpdesk", methods=["GET", "POST"])
@login_required
def student_helpdesk():
    """Student Help Desk to submit complaints/queries and track admin responses."""
    if current_user.is_admin:
        return redirect(url_for("helpdesk.manage_helpdesk"))

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        category = request.form.get("category", "Other").strip()
        description = request.form.get("description", "").strip()

        if len(subject) < 3 or len(description) < 10:
            flash("Please provide a subject and detailed description (at least 10 characters).", "danger")
            return redirect(url_for("helpdesk.student_helpdesk"))

        ticket = SupportTicket(
            user_id=current_user.id,
            subject=subject,
            category=category,
            description=description,
            status="Open",
        )
        db.session.add(ticket)
        db.session.commit()
        flash("Support ticket submitted. Administration will respond shortly.", "success")
        return redirect(url_for("helpdesk.student_helpdesk"))

    tickets = (
        SupportTicket.query.filter_by(user_id=current_user.id)
        .order_by(desc(SupportTicket.updated_at))
        .all()
    )
    return render_template(
        "student/helpdesk.html",
        tickets=tickets,
        categories=TICKET_CATEGORIES,
    )


@helpdesk_bp.route("/admin/helpdesk", methods=["GET"])
@admin_required
def manage_helpdesk():
    """Admin Help Desk console to view, filter, update status, and respond to tickets."""
    status_filter = request.args.get("status", "All").strip()
    category_filter = request.args.get("category", "All").strip()

    query = SupportTicket.query
    if status_filter in TICKET_STATUSES:
        query = query.filter(SupportTicket.status == status_filter)
    if category_filter != "All":
        query = query.filter(SupportTicket.category == category_filter)

    tickets = query.order_by(desc(SupportTicket.updated_at)).all()
    return render_template(
        "admin/manage_helpdesk.html",
        tickets=tickets,
        categories=TICKET_CATEGORIES,
        statuses=TICKET_STATUSES,
        status_filter=status_filter,
        category_filter=category_filter,
    )


@helpdesk_bp.route("/admin/helpdesk/<int:ticket_id>/respond", methods=["POST"])
@admin_required
def respond_ticket(ticket_id: int):
    """Add an admin response, update status, and notify the student."""
    ticket = db.get_or_404(SupportTicket, ticket_id)
    new_status = request.form.get("status", ticket.status).strip()
    message = request.form.get("message", "").strip()

    if new_status in TICKET_STATUSES:
        ticket.status = new_status
    ticket.updated_at = datetime.now(timezone.utc)

    if message:
        db.session.add(
            TicketResponse(
                ticket_id=ticket.id,
                responder_id=current_user.id,
                message=message,
            )
        )

    notify_user(
        user_id=ticket.user_id,
        title=f"Helpdesk Update (#{ticket.id}): {ticket.status}",
        message=message or f"Your support ticket '{ticket.subject}' status changed to {ticket.status}.",
        category="Helpdesk",
        link=url_for("helpdesk.student_helpdesk"),
    )
    db.session.commit()
    flash(f"Ticket #{ticket.id} updated ({ticket.status}).", "success")
    return redirect(url_for("helpdesk.manage_helpdesk"))
