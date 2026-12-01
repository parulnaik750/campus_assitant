import os

os.environ["TESTING"] = "true"

import pytest

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def app_ctx():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        admin = User(
            name="Test Admin",
            email="admin@campus.edu",
            department="Administration",
            role="admin",
        )
        admin.set_password("AdminPass123")
        teacher = User(
            name="Test Teacher",
            email="teacher@campus.edu",
            roll_number="FAC-CS-101",
            department="Computer Science",
            role="teacher",
        )
        teacher.set_password("TeacherPass123")
        student = User(
            name="Test Student",
            email="student@campus.edu",
            roll_number="CS2024001",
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


@pytest.fixture
def client(app_ctx):
    return app_ctx.test_client()


def test_student_registration_and_password_hashing(client, app_ctx):
    resp = client.post(
        "/register",
        data={
            "name": "Priya Verma",
            "roll_number": "CS2024099",
            "email": "priya@campus.edu",
            "department": "Computer Science",
            "semester": "3",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"registration successful" in resp.data.lower()

    with app_ctx.app_context():
        user = User.query.filter_by(email="priya@campus.edu").first()
        assert user is not None
        assert user.role == "student"
        assert user.password_hash != "StrongPassword123"
        assert user.check_password("StrongPassword123")


def test_student_login_and_logout(client):
    resp = client.post(
        "/login",
        data={
            "email": "student@campus.edu",
            "password": "StudentPass123",
            "portal": "student",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Test Student" in resp.data

    logout_resp = client.post("/logout", follow_redirects=True)
    assert logout_resp.status_code == 200
    assert b"logged out" in logout_resp.data


def test_student_cannot_access_admin_routes(client):
    # Unauthenticated user redirected to login
    unauth = client.get("/admin/dashboard")
    assert unauth.status_code == 302
    assert "/login" in unauth.headers["Location"]

    # Authenticated student blocked with 403
    client.post(
        "/login",
        data={
            "email": "student@campus.edu",
            "password": "StudentPass123",
            "portal": "student",
        },
    )
    forbidden = client.get("/admin/dashboard")
    assert forbidden.status_code == 403


def test_student_cannot_login_via_admin_portal(client):
    resp = client.post(
        "/login",
        data={
            "email": "student@campus.edu",
            "password": "StudentPass123",
            "portal": "admin",
        },
    )
    assert resp.status_code == 403


def test_admin_can_access_admin_dashboard(client):
    client.post(
        "/login",
        data={
            "email": "admin@campus.edu",
            "password": "AdminPass123",
            "portal": "admin",
        },
    )
    resp = client.get("/admin/dashboard")
    assert resp.status_code == 200
    assert b"Administrator Control Panel" in resp.data


def test_teacher_login_and_rbac(client):
    # Student cannot access teacher routes
    client.post(
        "/login",
        data={
            "email": "student@campus.edu",
            "password": "StudentPass123",
            "portal": "student",
        },
    )
    assert client.get("/teacher/dashboard").status_code == 403
    client.post("/logout")

    # Student cannot log in via teacher portal
    bad_portal = client.post(
        "/login",
        data={
            "email": "student@campus.edu",
            "password": "StudentPass123",
            "portal": "teacher",
        },
    )
    assert bad_portal.status_code == 403

    # Teacher login succeeds and accesses teacher portal, but cannot access admin portal
    ok = client.post(
        "/teacher/login",
        data={
            "email": "teacher@campus.edu",
            "password": "TeacherPass123",
            "portal": "teacher",
        },
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert b"Faculty / Teacher Portal" in ok.data
    assert client.get("/admin/dashboard").status_code == 403


def test_admin_registration_requires_code_when_admin_exists(client, app_ctx):
    # Without code -> rejected when an admin already exists
    fail_resp = client.post(
        "/register",
        data={
            "role": "admin",
            "name": "Unauthorized Admin",
            "email": "unauth_admin@campus.edu",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
    )
    assert fail_resp.status_code == 400

    # With matching ADMIN_REGISTRATION_CODE -> succeeds
    app_ctx.config["ADMIN_REGISTRATION_CODE"] = "SECRET-ADMIN-KEY"
    ok_resp = client.post(
        "/register",
        data={
            "role": "admin",
            "name": "Authorized Admin",
            "email": "new_admin@campus.edu",
            "auth_code": "SECRET-ADMIN-KEY",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=True,
    )
    assert ok_resp.status_code == 200
    with app_ctx.app_context():
        new_admin = User.query.filter_by(email="new_admin@campus.edu").first()
        assert new_admin is not None
        assert new_admin.role == "admin"
