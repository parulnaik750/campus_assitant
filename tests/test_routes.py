import io
import os
from datetime import date, datetime, timedelta, timezone

os.environ["TESTING"] = "true"

import pytest

from app import create_app
from app.extensions import db
from app.models import CampusEvent, ExamSchedule, Notice, Timetable, User


@pytest.fixture
def routes_app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        admin = User(
            name="Admin User",
            email="admin@campus.edu",
            department="Administration",
            role="admin",
        )
        admin.set_password("AdminPass123")
        teacher = User(
            name="Prof. Sharma",
            email="teacher@campus.edu",
            roll_number="FAC-CS-101",
            department="Computer Science",
            role="teacher",
        )
        teacher.set_password("TeacherPass123")
        student = User(
            name="Student User",
            email="student@campus.edu",
            roll_number="CS2024011",
            department="Computer Science",
            semester=5,
            role="student",
        )
        student.set_password("StudentPass123")
        db.session.add_all([admin, teacher, student])
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


def test_public_and_health_routes(routes_app):
    client = routes_app.test_client()
    home = client.get("/")
    assert home.status_code == 200
    assert b"AI-Based Smart Campus Assistant" in home.data

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["database"] == "connected"

    not_found = client.get("/nonexistent-campus-page")
    assert not_found.status_code == 404


def test_admin_crud_and_student_views(routes_app):
    client = routes_app.test_client()

    # Login as admin and create notice, event, timetable, exam
    client.post(
        "/login",
        data={"email": "admin@campus.edu", "password": "AdminPass123", "portal": "admin"},
    )

    client.post(
        "/admin/notices",
        data={
            "title": "Campus Wi-Fi Upgrade",
            "category": "Administration",
            "description": "Campus Wi-Fi maintenance on Sunday.",
        },
        follow_redirects=True,
    )
    client.post(
        "/admin/events",
        data={
            "title": "Cloud Dev Day",
            "description": "Deploy Flask apps to Vercel.",
            "event_date": (datetime.now(timezone.utc) + timedelta(days=4)).strftime("%Y-%m-%dT10:00"),
            "venue": "Seminar Hall 1",
            "organizer": "CS Department",
        },
        follow_redirects=True,
    )
    client.post(
        "/admin/timetable",
        data={
            "department": "Computer Science",
            "semester": "5",
            "day": "Monday",
            "subject": "Cloud Computing",
            "start_time": "10:00 AM",
            "end_time": "11:00 AM",
            "room": "CS-205",
        },
        follow_redirects=True,
    )
    client.post(
        "/admin/exams",
        data={
            "subject": "Cloud Computing",
            "exam_date": (date.today() + timedelta(days=10)).strftime("%Y-%m-%d"),
            "exam_time": "10:00 AM - 01:00 PM",
            "department": "Computer Science",
            "semester": "5",
            "room": "Hall A",
        },
        follow_redirects=True,
    )

    with routes_app.app_context():
        assert Notice.query.count() == 1
        assert CampusEvent.query.count() == 1
        assert Timetable.query.count() == 1
        assert ExamSchedule.query.count() == 1

    # Switch to student user and verify views
    client.post("/logout")
    client.post(
        "/login",
        data={"email": "student@campus.edu", "password": "StudentPass123", "portal": "student"},
    )

    assert b"Student User" in client.get("/student/dashboard").data
    assert b"Cloud Computing" in client.get("/student/timetable?day=Monday").data
    assert b"Hall A" in client.get("/student/exams").data
    assert b"Campus Wi-Fi Upgrade" in client.get("/student/notices?category=Administration").data
    assert b"Cloud Dev Day" in client.get("/student/events").data
    assert client.get("/student/chatbot").status_code == 200


def test_teacher_csv_upload_notices_and_exams(routes_app):
    client = routes_app.test_client()
    client.post(
        "/teacher/login",
        data={"email": "teacher@campus.edu", "password": "TeacherPass123", "portal": "teacher"},
    )

    csv_content = (
        "department,semester,day,subject,start_time,end_time,room\n"
        "Computer Science,5,Tuesday,Distributed Systems,09:00 AM,10:00 AM,CS-308\n"
    )
    upload_resp = client.post(
        "/teacher/timetable",
        data={
            "action": "upload_csv",
            "csv_file": (io.BytesIO(csv_content.encode("utf-8")), "timetable.csv"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert upload_resp.status_code == 200
    assert b"1 slot(s) added" in upload_resp.data

    client.post(
        "/teacher/notices",
        data={
            "title": "Assignment 2 Submission",
            "category": "Academic",
            "description": "Submit Distributed Systems assignment by Friday.",
        },
        follow_redirects=True,
    )
    client.post(
        "/teacher/exams",
        data={
            "subject": "Distributed Systems",
            "exam_date": (date.today() + timedelta(days=12)).strftime("%Y-%m-%d"),
            "exam_time": "10:00 AM - 01:00 PM",
            "department": "Computer Science",
            "semester": "5",
            "room": "Exam Hall D",
        },
        follow_redirects=True,
    )

    with routes_app.app_context():
        assert Timetable.query.filter_by(subject="Distributed Systems").count() == 1
        assert Notice.query.filter_by(title="Assignment 2 Submission").count() == 1
        assert ExamSchedule.query.filter_by(subject="Distributed Systems").count() == 1


def test_advanced_features_end_to_end(routes_app):
    """Verify Attendance, Study AI, Lost&Found, Placements, Notice Summarizer, Feedback, Assignments, Library, Helpdesk, Search, Notifications, and Campus Map."""
    client = routes_app.test_client()

    # Admin creates Notice, Attendance, Company+Placement, Assignment, Book, Location
    client.post(
        "/login",
        data={"email": "admin@campus.edu", "password": "AdminPass123", "portal": "admin"},
    )
    client.post(
        "/admin/notices",
        data={
            "title": "Exam Eligibility Notice",
            "category": "Examination",
            "description": "Minimum 75% attendance required by 15th Dec for Semester 5 students.",
        },
    )
    with routes_app.app_context():
        student = User.query.filter_by(email="student@campus.edu").first()
        student_id = student.id
        notice_id = Notice.query.first().id

    assert (
        client.post(
            "/admin/attendance",
            data={
                "action": "mark_record",
                "student_id": str(student_id),
                "subject": "DBMS",
                "date": date.today().strftime("%Y-%m-%d"),
                "status": "Absent",
            },
        ).status_code
        == 302
    )
    client.post(
        "/admin/placements",
        data={"action": "add_company", "name": "CloudCorp", "industry": "Cloud"},
    )
    client.post(
        "/admin/placements",
        data={
            "action": "add_placement",
            "company_id": "1",
            "role_title": "Backend Engineer",
            "department": "Computer Science",
            "eligibility": "7.0 CGPA",
            "salary_package": "9 LPA",
            "deadline": (date.today() + timedelta(days=10)).strftime("%Y-%m-%d"),
        },
    )
    client.post(
        "/admin/assignments",
        data={
            "action": "create_assignment",
            "title": "SQL Lab 1",
            "subject": "DBMS",
            "department": "Computer Science",
            "semester": "5",
            "due_date": (datetime.now(timezone.utc) + timedelta(days=5)).strftime("%Y-%m-%dT17:00"),
            "max_marks": "50",
            "description": "Write SQL joins.",
        },
    )
    client.post(
        "/admin/library",
        data={
            "title": "Database System Concepts",
            "author": "Silberschatz",
            "subject": "DBMS",
            "department": "Computer Science",
            "total_copies": "4",
            "available_copies": "3",
            "description": "DBMS reference.",
        },
    )
    client.post(
        "/admin/campus-map",
        data={
            "name": "Central Library",
            "category": "Library",
            "building": "Knowledge Block",
            "floor": "1st Floor",
            "description": "Main reading hall.",
        },
    )
    client.post("/logout")

    # Student tests all 12 new modules
    client.post(
        "/login",
        data={"email": "student@campus.edu", "password": "StudentPass123", "portal": "student"},
    )
    assert b"DBMS" in client.get("/student/attendance").data
    assert b"Study Assistant" in client.get("/student/study-assistant").data
    study_resp = client.post(
        "/api/study/ask",
        json={"subject": "DBMS", "mode": "notes", "question": "Explain 3NF normalization"},
    )
    assert study_resp.status_code == 200
    assert "3NF" in study_resp.get_json()["answer"]

    summary_resp = client.post(f"/api/notices/{notice_id}/summarize")
    assert summary_resp.status_code == 200
    assert "75%" in summary_resp.get_json()["summary"]

    assert (
        client.post(
            "/student/lost-found",
            data={
                "item_type": "Lost",
                "category": "Electronics",
                "title": "USB Drive",
                "location": "Lab 1",
                "item_date": date.today().strftime("%Y-%m-%d"),
                "description": "Black 32GB SanDisk",
            },
        ).status_code
        == 302
    )
    assert b"USB Drive" in client.get("/student/lost-found").data
    assert b"CloudCorp" in client.get("/student/placements").data
    assert (
        client.post(
            "/student/feedback",
            data={"category": "Academics", "rating": "5", "comments": "Great campus portal!"},
        ).status_code
        == 302
    )
    assert b"SQL Lab 1" in client.get("/student/assignments").data
    assert (
        client.post(
            "/student/assignments",
            data={"assignment_id": "1", "notes": "Completed SQL joins."},
        ).status_code
        == 302
    )
    assert b"Silberschatz" in client.get("/student/library?q=DBMS").data
    assert (
        client.post(
            "/student/helpdesk",
            data={
                "subject": "ID Card Issue",
                "category": "Academic",
                "description": "Need replacement student ID card.",
            },
        ).status_code
        == 302
    )
    assert b"ID Card Issue" in client.get("/student/helpdesk").data
    assert b"CloudCorp" in client.get("/student/search?q=CloudCorp").data
    assert client.get("/student/notifications").status_code == 200
    assert b"Central Library" in client.get("/student/campus-map").data
