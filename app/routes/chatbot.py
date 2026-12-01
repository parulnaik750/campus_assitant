from datetime import datetime, timezone

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import asc

from app.extensions import db
from app.models import ChatHistory
from app.services.chatbot_service import generate_chatbot_reply

chatbot_bp = Blueprint("chatbot", __name__)

SUGGESTED_QUESTIONS = [
    {"label": "Today's Timetable", "query": "What is my timetable today?", "icon": "bi-calendar-day"},
    {"label": "Monday Classes", "query": "Show my Monday timetable", "icon": "bi-calendar-week"},
    {"label": "Upcoming Exams", "query": "Show my upcoming examination schedule", "icon": "bi-journal-check"},
    {"label": "Latest Notices", "query": "What are the latest college notices?", "icon": "bi-megaphone"},
    {"label": "Campus Events", "query": "Tell me about upcoming campus events", "icon": "bi-calendar-event"},
    {"label": "Office Timings", "query": "What are the college office timings?", "icon": "bi-clock"},
    {"label": "Library Hours", "query": "What are the central library opening hours?", "icon": "bi-book"},
    {"label": "My Profile", "query": "Show my student profile details", "icon": "bi-person-badge"},
]


@chatbot_bp.route("/chatbot")
@chatbot_bp.route("/student/chatbot")
@login_required
def chat_page():
    """Render AI Smart Campus Assistant chat interface with persisted history."""
    history = (
        ChatHistory.query.filter_by(user_id=current_user.id)
        .order_by(asc(ChatHistory.created_at))
        .limit(50)
        .all()
    )
    return render_template(
        "student/chatbot.html",
        chat_history=history,
        suggested_questions=SUGGESTED_QUESTIONS,
    )


@chatbot_bp.route("/api/chatbot/ask", methods=["POST"])
@chatbot_bp.route("/chatbot/ask", methods=["POST"])
@login_required
def ask_chatbot():
    """Handle JSON chat requests, retrieve PostgreSQL data, and persist chat history."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Please enter a valid question."}), 400
    if len(question) > 500:
        return jsonify({"error": "Question is too long (maximum 500 characters)."}), 400

    reply = generate_chatbot_reply(current_user, question)

    record = ChatHistory(
        user_id=current_user.id,
        question=question,
        answer=reply["answer"],
        created_at=datetime.now(timezone.utc),
    )
    db.session.add(record)
    db.session.commit()

    return jsonify(
        {
            "id": record.id,
            "question": question,
            "answer": reply["answer"],
            "intent": reply["intent"],
            "sources": reply["sources"],
            "used_ai": reply["used_ai"],
            "timestamp": record.created_at.strftime("%I:%M %p"),
        }
    )


@chatbot_bp.route("/api/chatbot/clear", methods=["POST"])
@chatbot_bp.route("/chatbot/clear", methods=["POST"])
@login_required
def clear_history():
    """Clear the authenticated user's chat history from PostgreSQL."""
    ChatHistory.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return jsonify({"status": "cleared"})
