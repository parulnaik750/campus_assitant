from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import login_required
from sqlalchemy import desc, or_

from app.extensions import db
from app.models import Notice
from app.services.study_service import summarize_notice

notices_bp = Blueprint("notices", __name__)


@notices_bp.route("/notices")
@notices_bp.route("/student/notices")
@login_required
def view_notices():
    """Display college notices with keyword search and category filtering."""
    categories = current_app.config["NOTICE_CATEGORIES"]
    search_query = request.args.get("q", "").strip()
    selected_category = request.args.get("category", "All").strip()

    query = Notice.query
    if selected_category and selected_category != "All":
        query = query.filter(Notice.category == selected_category)

    if search_query:
        pattern = f"%{search_query}%"
        query = query.filter(
            or_(Notice.title.ilike(pattern), Notice.description.ilike(pattern))
        )

    notices = query.order_by(desc(Notice.created_at)).all()
    recent_cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7)
    recent_notice_ids = {
        n.id
        for n in notices
        if n.created_at
        and (
            n.created_at.astimezone(timezone.utc).replace(tzinfo=None)
            if n.created_at.tzinfo
            else n.created_at
        )
        >= recent_cutoff
    }

    return render_template(
        "student/notices.html",
        notices=notices,
        categories=categories,
        search_query=search_query,
        selected_category=selected_category,
        recent_notice_ids=recent_notice_ids,
    )


@notices_bp.route("/api/notices/<int:notice_id>/summarize", methods=["POST"])
@login_required
def summarize_notice_api(notice_id: int):
    """Return an AI or rule-based extractive summary strictly grounded in the notice."""
    notice = db.get_or_404(Notice, notice_id)
    summary_data = summarize_notice(notice.title, notice.description)
    return jsonify(
        {
            "id": notice.id,
            "title": notice.title,
            "category": notice.category,
            "published": notice.created_at.strftime("%d %b %Y"),
            **summary_data,
        }
    )
