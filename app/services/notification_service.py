from app.extensions import db
from app.models import Notification, User


def notify_user(
    user_id: int,
    title: str,
    message: str,
    category: str = "General",
    link: str | None = None,
) -> None:
    """Create a database-backed notification for a single user."""
    db.session.add(
        Notification(
            user_id=user_id,
            title=title[:180],
            message=message,
            category=category,
            link=link,
        )
    )


def notify_students(
    title: str,
    message: str,
    category: str = "General",
    department: str | None = None,
    semester: int | None = None,
    link: str | None = None,
) -> int:
    """Create database-backed notifications synchronously for matching students."""
    query = User.query.filter_by(role="student")
    if department and department != "All":
        query = query.filter(User.department == department)
    if semester:
        query = query.filter(User.semester == semester)

    students = query.all()
    for student in students:
        db.session.add(
            Notification(
                user_id=student.id,
                title=title[:180],
                message=message,
                category=category,
                link=link,
            )
        )
    return len(students)
