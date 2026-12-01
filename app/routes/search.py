from flask import Blueprint, render_template, request
from flask_login import login_required
from sqlalchemy import asc, desc, or_

from app.models import (
    Book,
    CampusEvent,
    Company,
    ExamSchedule,
    Internship,
    Notice,
    Placement,
    Timetable,
)

search_bp = Blueprint("search", __name__)


@search_bp.route("/search")
@search_bp.route("/student/search")
@login_required
def smart_search():
    """Global PostgreSQL search grouped across 7 campus categories."""
    query_text = request.args.get("q", "").strip()
    selected_scope = request.args.get("scope", "all").strip().lower()

    results = {
        "notices": [],
        "events": [],
        "timetable": [],
        "exams": [],
        "books": [],
        "placements": [],
        "internships": [],
    }
    total_matches = 0

    if query_text:
        pat = f"%{query_text}%"
        if selected_scope in {"all", "notices"}:
            results["notices"] = (
                Notice.query.filter(
                    or_(Notice.title.ilike(pat), Notice.description.ilike(pat), Notice.category.ilike(pat))
                )
                .order_by(desc(Notice.created_at))
                .limit(10)
                .all()
            )
        if selected_scope in {"all", "events"}:
            results["events"] = (
                CampusEvent.query.filter(
                    or_(
                        CampusEvent.title.ilike(pat),
                        CampusEvent.description.ilike(pat),
                        CampusEvent.venue.ilike(pat),
                        CampusEvent.organizer.ilike(pat),
                    )
                )
                .order_by(asc(CampusEvent.event_date))
                .limit(10)
                .all()
            )
        if selected_scope in {"all", "timetable"}:
            results["timetable"] = (
                Timetable.query.filter(
                    or_(
                        Timetable.subject.ilike(pat),
                        Timetable.department.ilike(pat),
                        Timetable.day.ilike(pat),
                        Timetable.room.ilike(pat),
                    )
                )
                .limit(12)
                .all()
            )
        if selected_scope in {"all", "exams"}:
            results["exams"] = (
                ExamSchedule.query.filter(
                    or_(
                        ExamSchedule.subject.ilike(pat),
                        ExamSchedule.department.ilike(pat),
                        ExamSchedule.room.ilike(pat),
                    )
                )
                .order_by(asc(ExamSchedule.exam_date))
                .limit(10)
                .all()
            )
        if selected_scope in {"all", "books"}:
            results["books"] = (
                Book.query.filter(
                    or_(
                        Book.title.ilike(pat),
                        Book.author.ilike(pat),
                        Book.subject.ilike(pat),
                        Book.description.ilike(pat),
                    )
                )
                .order_by(asc(Book.title))
                .limit(10)
                .all()
            )
        if selected_scope in {"all", "placements"}:
            results["placements"] = (
                Placement.query.join(Company)
                .filter(
                    or_(
                        Company.name.ilike(pat),
                        Placement.role_title.ilike(pat),
                        Placement.department.ilike(pat),
                        Placement.eligibility.ilike(pat),
                    )
                )
                .order_by(asc(Placement.deadline))
                .limit(10)
                .all()
            )
        if selected_scope in {"all", "internships"}:
            results["internships"] = (
                Internship.query.join(Company)
                .filter(
                    or_(
                        Company.name.ilike(pat),
                        Internship.role_title.ilike(pat),
                        Internship.department.ilike(pat),
                        Internship.eligibility.ilike(pat),
                    )
                )
                .order_by(asc(Internship.deadline))
                .limit(10)
                .all()
            )

        total_matches = sum(len(items) for items in results.values())

    return render_template(
        "student/search.html",
        query_text=query_text,
        selected_scope=selected_scope,
        results=results,
        total_matches=total_matches,
    )
