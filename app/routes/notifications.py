from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc

from app.extensions import db
from app.models import Notification

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.route("/notifications")
@notifications_bp.route("/student/notifications")
@login_required
def view_notifications():
    """Display database-backed in-app notifications for the current user."""
    filter_mode = request.args.get("filter", "all").strip().lower()
    query = Notification.query.filter_by(user_id=current_user.id)
    if filter_mode == "unread":
        query = query.filter_by(is_read=False)

    items = query.order_by(desc(Notification.created_at)).limit(60).all()
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()

    return render_template(
        "student/notifications.html",
        notifications=items,
        unread_count=unread_count,
        filter_mode=filter_mode,
    )


@notifications_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id: int):
    """Mark a single notification as read for the authenticated user."""
    notif = Notification.query.filter_by(
        id=notification_id, user_id=current_user.id
    ).first_or_404()
    notif.is_read = True
    db.session.commit()
    next_link = request.form.get("next_link", "").strip()
    if next_link.startswith("/"):
        return redirect(next_link)
    return redirect(url_for("notifications.view_notifications"))


@notifications_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all unread notifications as read for the authenticated user."""
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.view_notifications"))
