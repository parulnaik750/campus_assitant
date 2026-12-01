from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


class User(UserMixin, db.Model):
    """User account for both students and campus administrators."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    roll_number = db.Column(db.String(50), unique=True, nullable=True, index=True)
    department = db.Column(db.String(100), nullable=False, default="Computer Science")
    semester = db.Column(db.Integer, nullable=True)
    role = db.Column(db.String(20), nullable=False, default="student", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    notices = db.relationship(
        "Notice",
        back_populates="author",
        lazy="dynamic",
    )
    chat_histories = db.relationship(
        "ChatHistory",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        """Hash and store the user's password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plain-text password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        """Return True when the user has administrator privileges."""
        return self.role == "admin"

    @property
    def is_teacher(self) -> bool:
        """Return True when the user has teacher/faculty privileges."""
        return self.role == "teacher"

    @property
    def is_staff(self) -> bool:
        """Return True when the user is either a teacher or an administrator."""
        return self.role in {"teacher", "admin"}

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Load authenticated user by ID for Flask-Login."""
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class Notice(db.Model):
    """Official college notices and circulars."""

    __tablename__ = "notices"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), nullable=False, default="General", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    author = db.relationship("User", back_populates="notices")

    def __repr__(self) -> str:
        return f"<Notice {self.title}>"


class Timetable(db.Model):
    """Class timetable entries mapped by department, semester, and day."""

    __tablename__ = "timetables"

    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(100), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    day = db.Column(db.String(20), nullable=False, index=True)
    subject = db.Column(db.String(150), nullable=False)
    start_time = db.Column(db.String(20), nullable=False)
    end_time = db.Column(db.String(20), nullable=False)
    room = db.Column(db.String(60), nullable=False)

    def __repr__(self) -> str:
        return f"<Timetable {self.department} Sem-{self.semester} {self.day}: {self.subject}>"


class ExamSchedule(db.Model):
    """Upcoming and scheduled college examinations."""

    __tablename__ = "exam_schedules"

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(150), nullable=False)
    exam_date = db.Column(db.Date, nullable=False, index=True)
    exam_time = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(100), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    room = db.Column(db.String(60), nullable=False)

    def __repr__(self) -> str:
        return f"<ExamSchedule {self.subject} on {self.exam_date}>"


class CampusEvent(db.Model):
    """Campus events, workshops, seminars, and cultural/technical fests."""

    __tablename__ = "campus_events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    venue = db.Column(db.String(150), nullable=False)
    organizer = db.Column(db.String(120), nullable=False)

    def __repr__(self) -> str:
        return f"<CampusEvent {self.title}>"


class ChatHistory(db.Model):
    """Persistent conversation log for the AI Smart Campus Assistant."""

    __tablename__ = "chat_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", back_populates="chat_histories")

    def __repr__(self) -> str:
        return f"<ChatHistory user={self.user_id} at {self.created_at}>"


class FAQ(db.Model):
    """Frequently asked college questions, office timings, and department info."""

    __tablename__ = "faqs"

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), nullable=False, default="General", index=True)
    keywords = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<FAQ {self.category}: {self.question[:40]}>"


# ---------------------------------------------------------------------------
# Feature 1: Smart Attendance Tracker Models
# ---------------------------------------------------------------------------
class Attendance(db.Model):
    """Subject-wise attendance summary for each student."""

    __tablename__ = "attendances"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department = db.Column(db.String(100), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    subject = db.Column(db.String(150), nullable=False, index=True)
    total_classes = db.Column(db.Integer, nullable=False, default=0)
    attended_classes = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    student = db.relationship("User", foreign_keys=[student_id])
    records = db.relationship(
        "AttendanceRecord",
        back_populates="attendance",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def percentage(self) -> float:
        """Calculate dynamic attendance percentage."""
        if not self.total_classes or self.total_classes <= 0:
            return 0.0
        return round((self.attended_classes / self.total_classes) * 100.0, 1)

    @property
    def status(self) -> str:
        """Return attendance standing label based on 75% threshold."""
        pct = self.percentage
        if self.total_classes == 0:
            return "No Classes"
        if pct >= 75.0:
            return "Good"
        if pct >= 65.0:
            return "Warning"
        return "Low"

    @property
    def is_low(self) -> bool:
        """Return True when attendance is below the 75% requirement."""
        return self.total_classes > 0 and self.percentage < 75.0

    def __repr__(self) -> str:
        return f"<Attendance student={self.student_id} {self.subject}: {self.percentage}%>"


class AttendanceRecord(db.Model):
    """Individual dated class attendance entry."""

    __tablename__ = "attendance_records"

    id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(
        db.Integer,
        db.ForeignKey("attendances.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="Present")
    remarks = db.Column(db.String(255), nullable=True)
    marked_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    attendance = db.relationship("Attendance", back_populates="records")
    student = db.relationship("User", foreign_keys=[student_id])
    marker = db.relationship("User", foreign_keys=[marked_by])

    def __repr__(self) -> str:
        return f"<AttendanceRecord student={self.student_id} {self.date}: {self.status}>"


# ---------------------------------------------------------------------------
# Feature 3: Campus Lost and Found Model
# ---------------------------------------------------------------------------
class LostFoundItem(db.Model):
    """Lost and found item reports submitted by students or staff."""

    __tablename__ = "lost_found_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type = db.Column(db.String(20), nullable=False, default="Lost", index=True)
    title = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(60), nullable=False, default="Other", index=True)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(150), nullable=False)
    item_date = db.Column(db.Date, nullable=False, index=True)
    contact_info = db.Column(db.String(150), nullable=True)
    image_url = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="Open", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    reporter = db.relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<LostFoundItem {self.item_type}: {self.title}>"


# ---------------------------------------------------------------------------
# Feature 4: Placement & Internship Portal Models
# ---------------------------------------------------------------------------
class Company(db.Model):
    """Recruiting partner company profile."""

    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False, index=True)
    industry = db.Column(db.String(100), nullable=False, default="Technology")
    website = db.Column(db.String(300), nullable=True)
    location = db.Column(db.String(120), nullable=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    placements = db.relationship(
        "Placement",
        back_populates="company",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    internships = db.relationship(
        "Internship",
        back_populates="company",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Company {self.name}>"


class Placement(db.Model):
    """Full-time campus placement opportunity."""

    __tablename__ = "placements"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_title = db.Column(db.String(150), nullable=False)
    department = db.Column(db.String(120), nullable=False, index=True)
    eligibility = db.Column(db.String(200), nullable=False)
    salary_package = db.Column(db.String(80), nullable=False)
    deadline = db.Column(db.Date, nullable=False, index=True)
    apply_link = db.Column(db.String(400), nullable=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    company = db.relationship("Company", back_populates="placements")

    def __repr__(self) -> str:
        return f"<Placement {self.role_title}>"


class Internship(db.Model):
    """Student internship opportunity."""

    __tablename__ = "internships"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_title = db.Column(db.String(150), nullable=False)
    department = db.Column(db.String(120), nullable=False, index=True)
    eligibility = db.Column(db.String(200), nullable=False)
    stipend = db.Column(db.String(80), nullable=False)
    duration = db.Column(db.String(60), nullable=False, default="6 Months")
    deadline = db.Column(db.Date, nullable=False, index=True)
    apply_link = db.Column(db.String(400), nullable=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    company = db.relationship("Company", back_populates="internships")

    def __repr__(self) -> str:
        return f"<Internship {self.role_title}>"


# ---------------------------------------------------------------------------
# Feature 6: Student Feedback Model
# ---------------------------------------------------------------------------
class Feedback(db.Model):
    """Student campus & academic feedback submissions."""

    __tablename__ = "feedbacks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category = db.Column(db.String(80), nullable=False, default="General", index=True)
    rating = db.Column(db.Integer, nullable=False)
    comments = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    student = db.relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<Feedback {self.category} ({self.rating}/5)>"


# ---------------------------------------------------------------------------
# Feature 7: Assignment Management Models
# ---------------------------------------------------------------------------
class Assignment(db.Model):
    """Course assignment created by faculty or admin."""

    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    department = db.Column(db.String(100), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    subject = db.Column(db.String(150), nullable=False)
    due_date = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    max_marks = db.Column(db.Integer, nullable=False, default=100)
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    creator = db.relationship("User", foreign_keys=[created_by])
    submissions = db.relationship(
        "AssignmentSubmission",
        back_populates="assignment",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Assignment {self.title}>"


class AssignmentSubmission(db.Model):
    """Student submission and grading record for an assignment."""

    __tablename__ = "assignment_submissions"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_url = db.Column(db.String(500), nullable=True)
    file_name = db.Column(db.String(200), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    marks = db.Column(db.Integer, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="Submitted", index=True)
    submitted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    assignment = db.relationship("Assignment", back_populates="submissions")
    student = db.relationship("User", foreign_keys=[student_id])

    def __repr__(self) -> str:
        return f"<AssignmentSubmission assignment={self.assignment_id} student={self.student_id}>"


# ---------------------------------------------------------------------------
# Feature 8: Digital Library Model
# ---------------------------------------------------------------------------
class Book(db.Model):
    """Digital & physical campus library book catalog."""

    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    author = db.Column(db.String(150), nullable=False, index=True)
    subject = db.Column(db.String(120), nullable=False, index=True)
    isbn = db.Column(db.String(40), nullable=True)
    department = db.Column(db.String(100), nullable=False, default="Computer Science")
    description = db.Column(db.Text, nullable=False)
    total_copies = db.Column(db.Integer, nullable=False, default=5)
    available_copies = db.Column(db.Integer, nullable=False, default=5)
    resource_url = db.Column(db.String(400), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    @property
    def is_available(self) -> bool:
        return self.available_copies > 0

    def __repr__(self) -> str:
        return f"<Book {self.title} by {self.author}>"


# ---------------------------------------------------------------------------
# Feature 9: Student Help Desk Models
# ---------------------------------------------------------------------------
class SupportTicket(db.Model):
    """Student complaint or support query ticket."""

    __tablename__ = "support_tickets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(60), nullable=False, default="Other", index=True)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Open", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    student = db.relationship("User", foreign_keys=[user_id])
    responses = db.relationship(
        "TicketResponse",
        back_populates="ticket",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="TicketResponse.created_at.asc()",
    )

    def __repr__(self) -> str:
        return f"<SupportTicket #{self.id} {self.status}>"


class TicketResponse(db.Model):
    """Admin or staff response on a student support ticket."""

    __tablename__ = "ticket_responses"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(
        db.Integer,
        db.ForeignKey("support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    responder_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    ticket = db.relationship("SupportTicket", back_populates="responses")
    responder = db.relationship("User", foreign_keys=[responder_id])

    def __repr__(self) -> str:
        return f"<TicketResponse ticket={self.ticket_id}>"


# ---------------------------------------------------------------------------
# Feature 11: In-App Notification Model
# ---------------------------------------------------------------------------
class Notification(db.Model):
    """Database-backed in-app notifications for students."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="General", index=True)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<Notification user={self.user_id} {self.title}>"


# ---------------------------------------------------------------------------
# Feature 12: Campus Navigation Model
# ---------------------------------------------------------------------------
class CampusLocation(db.Model):
    """Campus buildings, departments, classrooms, labs, and facilities."""

    __tablename__ = "campus_locations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False, default="Department", index=True)
    building = db.Column(db.String(100), nullable=False)
    floor = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    timings = db.Column(db.String(120), nullable=True)
    map_image_url = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<CampusLocation {self.name}>"
