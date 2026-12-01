from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc, func

from app.extensions import db
from app.models import Feedback
from app.routes import admin_required

feedback_bp = Blueprint("feedback", __name__)

FEEDBACK_CATEGORIES = [
    "Academics",
    "Faculty",
    "Infrastructure",
    "Library",
    "Canteen & Hostel",
    "Portal & IT",
    "General",
]


@feedback_bp.route("/feedback", methods=["GET", "POST"])
@feedback_bp.route("/student/feedback", methods=["GET", "POST"])
@login_required
def submit_feedback():
    """Allow students to submit rated feedback (optionally anonymous) and view their submissions."""
    if request.method == "POST":
        category = request.form.get("category", "General").strip()
        rating_raw = request.form.get("rating", "").strip()
        comments = request.form.get("comments", "").strip()
        is_anonymous = request.form.get("is_anonymous") == "on"

        try:
            rating = int(rating_raw)
            if not (1 <= rating <= 5):
                raise ValueError
        except ValueError:
            flash("Please provide a rating between 1 and 5.", "danger")
            return redirect(url_for("feedback.submit_feedback"))

        if len(comments) < 5:
            flash("Please write at least 5 characters in your feedback comments.", "danger")
            return redirect(url_for("feedback.submit_feedback"))

        entry = Feedback(
            user_id=None if is_anonymous else current_user.id,
            category=category,
            rating=rating,
            comments=comments,
            is_anonymous=is_anonymous,
            status="Pending",
        )
        db.session.add(entry)
        db.session.commit()
        flash("Thank you! Your feedback has been recorded.", "success")
        return redirect(url_for("feedback.submit_feedback"))

    my_feedback = (
        Feedback.query.filter_by(user_id=current_user.id)
        .order_by(desc(Feedback.created_at))
        .all()
    )
    return render_template(
        "student/feedback.html",
        categories=FEEDBACK_CATEGORIES,
        my_feedback=my_feedback,
    )


@feedback_bp.route("/admin/feedback")
@admin_required
def manage_feedback():
    """Admin dashboard for reviewing student feedback and average ratings."""
    category_filter = request.args.get("category", "All").strip()
    status_filter = request.args.get("status", "All").strip()

    query = Feedback.query
    if category_filter != "All":
        query = query.filter(Feedback.category == category_filter)
    if status_filter in {"Pending", "Reviewed"}:
        query = query.filter(Feedback.status == status_filter)

    items = query.order_by(desc(Feedback.created_at)).all()
    avg_rating = db.session.query(func.avg(Feedback.rating)).scalar()
    avg_rating = round(float(avg_rating), 2) if avg_rating else 0.0
    pending_count = Feedback.query.filter_by(status="Pending").count()

    return render_template(
        "admin/manage_feedback.html",
        items=items,
        categories=FEEDBACK_CATEGORIES,
        category_filter=category_filter,
        status_filter=status_filter,
        avg_rating=avg_rating,
        pending_count=pending_count,
    )


@feedback_bp.route("/admin/feedback/<int:feedback_id>/review", methods=["POST"])
@admin_required
def mark_reviewed(feedback_id: int):
    """Mark a feedback entry as reviewed."""
    entry = db.get_or_404(Feedback, feedback_id)
    entry.status = "Reviewed"
    db.session.commit()
    flash("Feedback marked as Reviewed.", "success")
    return redirect(url_for("feedback.manage_feedback"))
