import logging
from datetime import datetime, timezone

import requests
from flask import current_app
from sqlalchemy import asc, desc

from app.models import FAQ, CampusEvent, ExamSchedule, Notice, Timetable, User
from app.services.nlp_service import (
    compute_similarity,
    detect_intent,
    extract_day,
    extract_department,
    extract_semester,
    tokenize,
)

logger = logging.getLogger(__name__)

FALLBACK_RESPONSE = (
    "Sorry, I could not find this information in the college database. "
    "Please contact the college administration."
)

DAY_ORDER = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}


def _format_timetable_reply(user: User | None, question: str) -> tuple[str, list[str]]:
    """Retrieve matching timetable records from PostgreSQL and format a clear answer."""
    day = extract_day(question)
    department = extract_department(question) or (
        user.department if user and not user.is_admin else None
    )
    semester = extract_semester(question) or (
        user.semester if user and not user.is_admin else None
    )

    if day == "Sunday":
        return (
            "Sunday is a weekend holiday with no scheduled regular classes.",
            ["Timetable"],
        )

    query = Timetable.query
    if department:
        query = query.filter(Timetable.department.ilike(f"%{department}%"))
    if semester:
        query = query.filter(Timetable.semester == semester)
    if day:
        query = query.filter(Timetable.day.ilike(day))

    entries = query.order_by(Timetable.start_time.asc()).all()

    # Check if user asked about a specific subject (e.g., "When is my DBMS class?")
    q_tokens = set(tokenize(question)) - {
        "timetable", "class", "today", "tomorrow", "monday", "tuesday",
        "wednesday", "thursday", "friday", "saturday", "room", "when", "where",
    }
    if entries and q_tokens:
        subject_hits = [
            item for item in entries if q_tokens & set(tokenize(item.subject))
        ]
        if subject_hits:
            entries = subject_hits

    if not entries and (department or semester):
        fallback_q = Timetable.query
        if day:
            fallback_q = fallback_q.filter(Timetable.day.ilike(day))
        if department:
            fallback_q = fallback_q.filter(Timetable.department.ilike(f"%{department}%"))
        entries = fallback_q.order_by(Timetable.start_time.asc()).limit(12).all()

    if not entries:
        return ("", [])

    entries.sort(key=lambda item: (DAY_ORDER.get(item.day, 99), item.start_time))
    entries = entries[:15]

    header_parts = ["Class Timetable"]
    if department:
        header_parts.append(department)
    if semester:
        header_parts.append(f"Semester {semester}")
    if day:
        header_parts.append(f"({day})")

    lines = ["Here is the " + " - ".join(header_parts) + ":"]
    for item in entries:
        lines.append(
            f"• {item.day} | {item.start_time} – {item.end_time}: "
            f"{item.subject} (Room {item.room})"
        )
    return ("\n".join(lines), ["Timetable"])


def _format_exam_reply(user: User | None, question: str) -> tuple[str, list[str]]:
    """Retrieve examination schedule records from PostgreSQL."""
    department = extract_department(question) or (
        user.department if user and not user.is_admin else None
    )
    semester = extract_semester(question) or (
        user.semester if user and not user.is_admin else None
    )

    query = ExamSchedule.query
    if department:
        query = query.filter(ExamSchedule.department.ilike(f"%{department}%"))
    if semester:
        query = query.filter(ExamSchedule.semester == semester)

    q_tokens = set(tokenize(question)) - {"exam", "date", "dates", "hall", "room", "upcoming", "next"}
    exams = query.order_by(asc(ExamSchedule.exam_date)).limit(25).all()

    if not exams:
        return ("", [])

    subject_matches = [
        ex for ex in exams if q_tokens & set(tokenize(ex.subject))
    ]
    selected = subject_matches if subject_matches else exams[:10]

    today = datetime.now().date()
    lines = ["Examination Schedule:"]
    for exam in selected:
        date_str = exam.exam_date.strftime("%d %b %Y (%A)")
        days_diff = (exam.exam_date - today).days
        countdown = (
            "Today"
            if days_diff == 0
            else f"in {days_diff} day{'s' if days_diff != 1 else ''}"
            if days_diff > 0
            else "Completed"
        )
        lines.append(
            f"• {exam.subject} — {date_str} ({countdown}) | {exam.exam_time} | "
            f"Room {exam.room} ({exam.department}, Sem {exam.semester})"
        )
    return ("\n".join(lines), ["Examination Schedule"])


def _format_notice_reply(question: str) -> tuple[str, list[str]]:
    """Retrieve relevant or latest college notices from PostgreSQL."""
    notices = Notice.query.order_by(desc(Notice.created_at)).limit(25).all()
    if not notices:
        return ("", [])

    scored: list[tuple[float, Notice]] = []
    for notice in notices:
        combined = f"{notice.title} {notice.category} {notice.description}"
        score = compute_similarity(question, combined)
        scored.append((score, notice))

    scored.sort(key=lambda item: item[0], reverse=True)
    q_tokens = set(tokenize(question))
    generic_notice_query = q_tokens <= {"notice", "latest", "recent", "news", "important", "college"}

    if generic_notice_query or scored[0][0] < 0.2:
        selected = notices[:5]
        header = "Latest College Notices:"
    else:
        selected = [n for s, n in scored if s >= 0.18][:5] or notices[:3]
        header = "Matching College Notices:"

    lines = [header]
    for notice in selected:
        date_str = notice.created_at.strftime("%d %b %Y")
        snippet = notice.description[:170].strip()
        if len(notice.description) > 170:
            snippet += "..."
        lines.append(f"• [{notice.category}] {notice.title} ({date_str}): {snippet}")
    return ("\n".join(lines), ["College Notices"])


def _format_event_reply(question: str) -> tuple[str, list[str]]:
    """Retrieve campus events from PostgreSQL."""
    now = datetime.now(timezone.utc)
    upcoming = (
        CampusEvent.query.filter(CampusEvent.event_date >= now)
        .order_by(asc(CampusEvent.event_date))
        .limit(15)
        .all()
    )
    events = upcoming or CampusEvent.query.order_by(desc(CampusEvent.event_date)).limit(10).all()
    if not events:
        return ("", [])

    scored = [
        (compute_similarity(question, f"{ev.title} {ev.description} {ev.venue} {ev.organizer}"), ev)
        for ev in events
    ]
    scored.sort(key=lambda item: item[0], reverse=True)
    selected = [ev for s, ev in scored if s >= 0.2][:5] or events[:5]

    lines = ["Upcoming Campus Events:"]
    for ev in selected:
        date_str = ev.event_date.strftime("%d %b %Y, %I:%M %p")
        lines.append(
            f"• {ev.title} — {date_str} at {ev.venue} (Organizer: {ev.organizer}). "
            f"{ev.description[:140]}{'...' if len(ev.description) > 140 else ''}"
        )
    return ("\n".join(lines), ["Campus Events"])


def _match_faq_reply(question: str) -> tuple[str, list[str], float]:
    """Match user question against PostgreSQL FAQs using similarity scoring."""
    faqs = FAQ.query.all()
    if not faqs:
        return ("", [], 0.0)

    best_score = 0.0
    best_faq: FAQ | None = None
    for faq in faqs:
        score = compute_similarity(
            question,
            f"{faq.question} {faq.category}",
            keywords=faq.keywords,
        )
        if score > best_score:
            best_score = score
            best_faq = faq

    if best_faq and best_score >= 0.28:
        return (best_faq.answer, [f"FAQ ({best_faq.category})"], best_score)
    return ("", [], best_score)


def _refine_with_gemini(question: str, db_context: str) -> str | None:
    """Optionally polish grounded database facts using Gemini API if configured."""
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key or not db_context:
        return None

    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    system_prompt = (
        "You are the AI Smart Campus Assistant for a college portal. "
        "Rewrite the verified PostgreSQL database records below into a concise, "
        "friendly, well-formatted response for the student. "
        "STRICT RULE: Only state facts, dates, rooms, timings, and details present "
        "in the provided database records. Never invent or guess any information. "
        f'If the records do not answer the question, respond with: "{FALLBACK_RESPONSE}"'
    )
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"{system_prompt}\n\n"
                            f"Student Question: {question}\n\n"
                            f"Verified Database Records:\n{db_context}"
                        )
                    }
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 450,
        },
    }

    try:
        response = requests.post(endpoint, json=payload, timeout=8)
        response.raise_for_status()
        data = response.json()
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                return text
    except Exception as exc:
        logger.warning("Gemini API fallback triggered: %s", exc)
    return None


def generate_chatbot_reply(user: User | None, question: str) -> dict:
    """Process a student's question with Python NLP and PostgreSQL data retrieval."""
    cleaned = (question or "").strip()
    if not cleaned:
        return {
            "answer": "Please enter a question about your timetable, exams, notices, events, or campus facilities.",
            "intent": "help",
            "sources": [],
            "used_ai": False,
        }

    intent, confidence = detect_intent(cleaned)

    if intent == "greeting":
        name = user.name.split()[0] if user and user.name else "there"
        return {
            "answer": (
                f"Hello {name}! I am your AI Smart Campus Assistant. "
                "Ask me about your class timetable, upcoming exams, latest college notices, "
                "campus events, office timings, library hours, or department info."
            ),
            "intent": "greeting",
            "sources": [],
            "used_ai": False,
        }

    if intent == "help":
        return {
            "answer": (
                "Here is what I can help you with using live college database records:\n"
                "• Timetable: 'What is my Monday timetable?' or 'Today's classes'\n"
                "• Exams: 'Show my upcoming exam schedule' or 'When is DBMS exam?'\n"
                "• Notices: 'Latest college notices' or 'Scholarship notice'\n"
                "• Events: 'Upcoming campus events' or 'Hackathon details'\n"
                "• Campus Info & FAQs: 'College office timings', 'Library hours', 'Attendance rule'"
            ),
            "intent": "help",
            "sources": [],
            "used_ai": False,
        }

    if intent == "profile" and user:
        return {
            "answer": (
                f"Your Student Profile Details:\n"
                f"• Name: {user.name}\n"
                f"• Roll Number: {user.roll_number or 'N/A'}\n"
                f"• Department: {user.department}\n"
                f"• Semester: {user.semester or 'N/A'}\n"
                f"• Email: {user.email}"
            ),
            "intent": "profile",
            "sources": ["Student Profile"],
            "used_ai": False,
        }

    faq_answer, faq_sources, faq_score = _match_faq_reply(cleaned)

    db_answer = ""
    sources: list[str] = []

    if faq_score >= 0.52:
        db_answer, sources = faq_answer, faq_sources
        intent = "faq"
    elif intent == "timetable":
        db_answer, sources = _format_timetable_reply(user, cleaned)
    elif intent == "exam":
        db_answer, sources = _format_exam_reply(user, cleaned)
    elif intent == "notice":
        db_answer, sources = _format_notice_reply(cleaned)
    elif intent == "event":
        db_answer, sources = _format_event_reply(cleaned)
    elif intent == "faq":
        db_answer, sources = faq_answer, faq_sources

    if not db_answer and faq_answer:
        db_answer, sources = faq_answer, faq_sources
        intent = "faq"

    if not db_answer:
        notice_ans, notice_src = _format_notice_reply(cleaned)
        if notice_ans and any(
            compute_similarity(cleaned, f"{n.title} {n.description}") >= 0.25
            for n in Notice.query.order_by(desc(Notice.created_at)).limit(10).all()
        ):
            db_answer, sources = notice_ans, notice_src
            intent = "notice"

    if not db_answer:
        event_ans, event_src = _format_event_reply(cleaned)
        if event_ans and any(
            compute_similarity(cleaned, f"{e.title} {e.description}") >= 0.25
            for e in CampusEvent.query.limit(10).all()
        ):
            db_answer, sources = event_ans, event_src
            intent = "event"

    if not db_answer:
        return {
            "answer": FALLBACK_RESPONSE,
            "intent": intent if confidence > 0 else "unknown",
            "sources": [],
            "used_ai": False,
        }

    ai_answer = _refine_with_gemini(cleaned, db_answer)
    if ai_answer:
        return {
            "answer": ai_answer,
            "intent": intent,
            "sources": sources,
            "used_ai": True,
        }

    return {
        "answer": db_answer,
        "intent": intent,
        "sources": sources,
        "used_ai": False,
    }
