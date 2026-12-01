import os
from datetime import date, datetime, timedelta, timezone

os.environ["TESTING"] = "true"

import pytest

from app import create_app
from app.extensions import db
from app.models import FAQ, CampusEvent, ChatHistory, ExamSchedule, Notice, Timetable, User
from app.services.chatbot_service import FALLBACK_RESPONSE
from app.services.nlp_service import (
    compute_similarity,
    detect_intent,
    extract_day,
    extract_department,
    extract_semester,
    preprocess_text,
)


@pytest.fixture
def chatbot_app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        student = User(
            name="Riya Patel",
            email="riya@campus.edu",
            roll_number="CS2024002",
            department="Computer Science",
            semester=5,
            role="student",
        )
        student.set_password("StudentPass123")
        db.session.add(student)

        db.session.add(
            Timetable(
                department="Computer Science",
                semester=5,
                day="Monday",
                subject="Database Management Systems",
                start_time="09:00 AM",
                end_time="10:00 AM",
                room="CS-301",
            )
        )
        db.session.add(
            ExamSchedule(
                subject="Artificial Intelligence",
                exam_date=date.today() + timedelta(days=5),
                exam_time="10:00 AM - 01:00 PM",
                department="Computer Science",
                semester=5,
                room="Exam Hall B",
            )
        )
        db.session.add(
            Notice(
                title="Scholarship Renewal Deadline",
                description="Submit scholarship forms before Friday at Student Welfare Office.",
                category="Scholarship",
            )
        )
        db.session.add(
            CampusEvent(
                title="AI Innovation Hackathon",
                description="Annual 24-hour coding event.",
                event_date=datetime.now(timezone.utc) + timedelta(days=3),
                venue="Main Auditorium",
                organizer="Tech Club",
            )
        )
        db.session.add(
            FAQ(
                question="What are the college office timings?",
                answer="College administrative office is open Monday to Friday from 9:00 AM to 5:00 PM.",
                category="Administration",
                keywords="office timings hours open close",
            )
        )
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


def test_nlp_preprocessing_and_entities():
    assert preprocess_text("  What's my MONDAY Timetable?! ") == "what s my monday timetable"
    assert extract_day("Show Monday classes") == "Monday"
    assert extract_semester("Timetable for sem 5") == 5
    assert extract_department("CSE exam schedule") == "Computer Science"
    intent, _ = detect_intent("Show my Monday timetable")
    assert intent == "timetable"
    profile_intent, _ = detect_intent("Show my student profile details")
    assert profile_intent == "profile"
    assert compute_similarity("office timings", "What are the college office timings?") > 0.4


def test_chatbot_retrieves_database_records_and_persists_history(chatbot_app):
    client = chatbot_app.test_client()
    client.post(
        "/login",
        data={"email": "riya@campus.edu", "password": "StudentPass123", "portal": "student"},
    )

    # Timetable retrieval via subject abbreviation ("dbms")
    res1 = client.post("/api/chatbot/ask", json={"question": "When is my DBMS class?"})
    assert res1.status_code == 200
    assert "Database Management Systems" in res1.get_json()["answer"]

    # Profile retrieval
    res_profile = client.post("/api/chatbot/ask", json={"question": "Show my student profile details"})
    assert res_profile.status_code == 200
    assert "CS2024002" in res_profile.get_json()["answer"]

    # Exam retrieval
    res2 = client.post("/api/chatbot/ask", json={"question": "When is my AI exam?"})
    assert res2.status_code == 200
    assert "Artificial Intelligence" in res2.get_json()["answer"]

    # Notice retrieval
    res3 = client.post("/api/chatbot/ask", json={"question": "Show latest college notices"})
    assert res3.status_code == 200
    assert "Scholarship Renewal Deadline" in res3.get_json()["answer"]

    # Event retrieval
    res4 = client.post("/api/chatbot/ask", json={"question": "Any upcoming campus events?"})
    assert res4.status_code == 200
    assert "AI Innovation Hackathon" in res4.get_json()["answer"]

    # FAQ retrieval
    res5 = client.post("/api/chatbot/ask", json={"question": "What are college office timings?"})
    assert res5.status_code == 200
    assert "9:00 AM to 5:00 PM" in res5.get_json()["answer"]

    # Unknown query returns exact fallback
    res6 = client.post(
        "/api/chatbot/ask",
        json={"question": "What is the price of coffee on Mars?"},
    )
    assert res6.status_code == 200
    assert res6.get_json()["answer"] == FALLBACK_RESPONSE

    with chatbot_app.app_context():
        assert ChatHistory.query.count() == 7
