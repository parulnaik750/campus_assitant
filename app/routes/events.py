from datetime import datetime, timezone

from flask import Blueprint, render_template, request
from flask_login import login_required
from sqlalchemy import asc, desc, or_

from app.models import CampusEvent

events_bp = Blueprint("events", __name__)


@events_bp.route("/events")
@events_bp.route("/student/events")
@login_required
def view_events():
    """Display campus events with search and upcoming/past filter."""
    search_query = request.args.get("q", "").strip()
    timeline = request.args.get("filter", "upcoming").strip().lower()
    now_utc = datetime.now(timezone.utc)

    query = CampusEvent.query
    if timeline == "upcoming":
        query = query.filter(CampusEvent.event_date >= now_utc).order_by(
            asc(CampusEvent.event_date)
        )
    elif timeline == "past":
        query = query.filter(CampusEvent.event_date < now_utc).order_by(
            desc(CampusEvent.event_date)
        )
    else:
        query = query.order_by(asc(CampusEvent.event_date))

    if search_query:
        pattern = f"%{search_query}%"
        query = query.filter(
            or_(
                CampusEvent.title.ilike(pattern),
                CampusEvent.description.ilike(pattern),
                CampusEvent.venue.ilike(pattern),
                CampusEvent.organizer.ilike(pattern),
            )
        )

    events = query.all()

    return render_template(
        "student/events.html",
        events=events,
        search_query=search_query,
        timeline=timeline,
        now_utc=now_utc,
    )
