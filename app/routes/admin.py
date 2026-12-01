from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import asc, desc, or_

from app.extensions import db
from app.models import FAQ, CampusEvent, ExamSchedule, Notice, Timetable, User
from app.routes import admin_required
from app.services.notification_service import notify_students

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    """Render administrator dashboard with system metrics and FAQ management."""
    total_students = User.query.filter_by(role="student").count()
    total_teachers = User.query.filter_by(role="teacher").count()
    total_notices = Notice.query.count()
    total_events = CampusEvent.query.count()
    total_timetable = Timetable.query.count()
    total_exams = ExamSchedule.query.count()
    total_faqs = FAQ.query.count()

    recent_notices = Notice.query.order_by(desc(Notice.created_at)).limit(5).all()
    recent_students = (
        User.query.filter_by(role="student")
        .order_by(desc(User.created_at))
        .limit(5)
        .all()
    )
    faqs = FAQ.query.order_by(desc(FAQ.created_at)).all()

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_teachers=total_teachers,
        total_notices=total_notices,
        total_events=total_events,
        total_timetable=total_timetable,
        total_exams=total_exams,
        total_faqs=total_faqs,
        recent_notices=recent_notices,
        recent_students=recent_students,
        faqs=faqs,
    )


@admin_bp.route("/seed-sample-data", methods=["POST"])
@admin_required
def seed_sample_data_route():
    """Allow an authenticated administrator to seed missing sample college data."""
    from app import seed_campus_data

    counts = seed_campus_data(admin_user=current_user)
    added_total = sum(counts.values())
    if added_total == 0:
        flash("Sample data already exists in all tables.", "info")
    else:
        flash(
            f"Loaded sample data: {counts['timetables']} timetable slots, "
            f"{counts['exams']} exams, {counts['notices']} notices, "
            f"{counts['events']} events, {counts['faqs']} FAQs.",
            "success",
        )
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/faqs/add", methods=["POST"])
@admin_required
def add_faq():
    """Add a new FAQ record for the AI chatbot knowledge base."""
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    category = request.form.get("category", "General").strip() or "General"
    keywords = request.form.get("keywords", "").strip()

    if not question or not answer:
        flash("FAQ question and answer are required.", "danger")
        return redirect(url_for("admin.dashboard"))

    faq = FAQ(question=question, answer=answer, category=category, keywords=keywords)
    db.session.add(faq)
    db.session.commit()
    flash("FAQ entry added to chatbot knowledge base.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/faqs/<int:faq_id>/delete", methods=["POST"])
@admin_required
def delete_faq(faq_id: int):
    """Delete an FAQ entry."""
    faq = db.get_or_404(FAQ, faq_id)
    db.session.delete(faq)
    db.session.commit()
    flash("FAQ entry deleted.", "info")
    return redirect(url_for("admin.dashboard"))


# ---------------------------------------------------------------------------
# Student Management
# ---------------------------------------------------------------------------
@admin_bp.route("/students", methods=["GET", "POST"])
@admin_required
def manage_students():
    """List, search, and create student, teacher, or admin accounts."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        role = request.form.get("role", "student").strip().lower()
        if role not in {"student", "teacher", "admin"}:
            role = "student"

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        roll_number = request.form.get("roll_number", "").strip().upper()
        department = request.form.get("department", "").strip() or "Administration"
        semester_raw = request.form.get("semester", "").strip()
        password = request.form.get("password", "").strip()

        if not all([name, email, password]):
            flash("Name, email, and password are required.", "danger")
            return redirect(url_for("admin.manage_students"))

        if role == "student" and not all([roll_number, department, semester_raw]):
            flash("Roll number, department, and semester are required for students.", "danger")
            return redirect(url_for("admin.manage_students"))

        if User.query.filter_by(email=email).first():
            flash("A user with this email already exists.", "danger")
            return redirect(url_for("admin.manage_students"))

        if roll_number and User.query.filter_by(roll_number=roll_number).first():
            flash("An account with this roll number / ID already exists.", "danger")
            return redirect(url_for("admin.manage_students"))

        semester = None
        if role == "student":
            try:
                semester = int(semester_raw)
                if not 1 <= semester <= 8:
                    raise ValueError
            except ValueError:
                flash("Semester must be between 1 and 8.", "danger")
                return redirect(url_for("admin.manage_students"))

        user = User(
            name=name,
            email=email,
            roll_number=roll_number or None,
            department=department,
            semester=semester,
            role=role,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash(f"{role.capitalize()} account for {name} added successfully.", "success")
        return redirect(url_for("admin.manage_students", role=role))

    search = request.args.get("q", "").strip()
    dept_filter = request.args.get("department", "").strip()
    role_filter = request.args.get("role", "all").strip().lower()

    query = User.query
    if role_filter in {"student", "teacher", "admin"}:
        query = query.filter_by(role=role_filter)
    if dept_filter:
        query = query.filter(User.department == dept_filter)
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                User.name.ilike(pattern),
                User.email.ilike(pattern),
                User.roll_number.ilike(pattern),
            )
        )

    students = query.order_by(desc(User.created_at)).all()
    return render_template(
        "admin/manage_students.html",
        students=students,
        departments=departments,
        search=search,
        dept_filter=dept_filter,
        role_filter=role_filter,
    )


@admin_bp.route("/students/<int:student_id>/edit", methods=["POST"])
@admin_required
def edit_student(student_id: int):
    """Update student profile details."""
    student = db.get_or_404(User, student_id)
    if student.is_admin:
        flash("Administrator accounts cannot be edited here.", "warning")
        return redirect(url_for("admin.manage_students"))

    name = request.form.get("name", "").strip()
    roll_number = request.form.get("roll_number", "").strip().upper()
    department = request.form.get("department", "").strip()
    semester_raw = request.form.get("semester", "").strip()

    if not all([name, roll_number, department, semester_raw]):
        flash("All fields are required to update a student.", "danger")
        return redirect(url_for("admin.manage_students"))

    existing_roll = User.query.filter(
        User.roll_number == roll_number, User.id != student.id
    ).first()
    if existing_roll:
        flash("Another student already uses that roll number.", "danger")
        return redirect(url_for("admin.manage_students"))

    try:
        semester = int(semester_raw)
        if not 1 <= semester <= 8:
            raise ValueError
    except ValueError:
        flash("Semester must be between 1 and 8.", "danger")
        return redirect(url_for("admin.manage_students"))

    student.name = name
    student.roll_number = roll_number
    student.department = department
    student.semester = semester
    db.session.commit()
    flash(f"Updated student {student.name}.", "success")
    return redirect(url_for("admin.manage_students"))


@admin_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@admin_required
def delete_student(student_id: int):
    """Delete a student account."""
    student = db.get_or_404(User, student_id)
    if student.id == current_user.id or student.is_admin:
        flash("Cannot delete administrator accounts.", "danger")
        return redirect(url_for("admin.manage_students"))

    db.session.delete(student)
    db.session.commit()
    flash("Student account removed.", "info")
    return redirect(url_for("admin.manage_students"))


# ---------------------------------------------------------------------------
# Notice Management
# ---------------------------------------------------------------------------
@admin_bp.route("/notices", methods=["GET", "POST"])
@admin_required
def manage_notices():
    """View, search, and create college notices."""
    categories = current_app.config["NOTICE_CATEGORIES"]

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "General").strip()

        if not title or not description:
            flash("Notice title and description are required.", "danger")
            return redirect(url_for("admin.manage_notices"))

        notice = Notice(
            title=title,
            description=description,
            category=category,
            created_by=current_user.id,
        )
        db.session.add(notice)
        notify_students(
            title=f"New Notice ({category}): {title}",
            message=description[:180],
            category="Notice",
            link=url_for("notices.view_notices"),
        )
        db.session.commit()
        flash("Notice published successfully.", "success")
        return redirect(url_for("admin.manage_notices"))

    notices = Notice.query.order_by(desc(Notice.created_at)).all()
    return render_template(
        "admin/manage_notices.html",
        notices=notices,
        categories=categories,
    )


@admin_bp.route("/notices/<int:notice_id>/edit", methods=["POST"])
@admin_required
def edit_notice(notice_id: int):
    """Update an existing notice."""
    notice = db.get_or_404(Notice, notice_id)
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "General").strip()

    if not title or not description:
        flash("Notice title and description are required.", "danger")
        return redirect(url_for("admin.manage_notices"))

    notice.title = title
    notice.description = description
    notice.category = category
    db.session.commit()
    flash("Notice updated successfully.", "success")
    return redirect(url_for("admin.manage_notices"))


@admin_bp.route("/notices/<int:notice_id>/delete", methods=["POST"])
@admin_required
def delete_notice(notice_id: int):
    """Delete a notice."""
    notice = db.get_or_404(Notice, notice_id)
    db.session.delete(notice)
    db.session.commit()
    flash("Notice deleted.", "info")
    return redirect(url_for("admin.manage_notices"))


# ---------------------------------------------------------------------------
# Campus Event Management
# ---------------------------------------------------------------------------
@admin_bp.route("/events", methods=["GET", "POST"])
@admin_required
def manage_events():
    """List and create campus events."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        event_date_raw = request.form.get("event_date", "").strip()
        venue = request.form.get("venue", "").strip()
        organizer = request.form.get("organizer", "").strip()

        if not all([title, description, event_date_raw, venue, organizer]):
            flash("All event fields are required.", "danger")
            return redirect(url_for("admin.manage_events"))

        try:
            parsed_dt = datetime.fromisoformat(event_date_raw)
            if parsed_dt.tzinfo is None:
                parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
        except ValueError:
            flash("Invalid event date and time format.", "danger")
            return redirect(url_for("admin.manage_events"))

        event = CampusEvent(
            title=title,
            description=description,
            event_date=parsed_dt,
            venue=venue,
            organizer=organizer,
        )
        db.session.add(event)
        notify_students(
            title=f"Upcoming Event: {title}",
            message=f"{parsed_dt.strftime('%d %b %Y, %I:%M %p')} at {venue}",
            category="Event",
            link=url_for("events.view_events"),
        )
        db.session.commit()
        flash("Campus event created successfully.", "success")
        return redirect(url_for("admin.manage_events"))

    events = CampusEvent.query.order_by(desc(CampusEvent.event_date)).all()
    return render_template("admin/manage_events.html", events=events)


@admin_bp.route("/events/<int:event_id>/edit", methods=["POST"])
@admin_required
def edit_event(event_id: int):
    """Update an existing campus event."""
    event = db.get_or_404(CampusEvent, event_id)
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    event_date_raw = request.form.get("event_date", "").strip()
    venue = request.form.get("venue", "").strip()
    organizer = request.form.get("organizer", "").strip()

    if not all([title, description, event_date_raw, venue, organizer]):
        flash("All event fields are required.", "danger")
        return redirect(url_for("admin.manage_events"))

    try:
        parsed_dt = datetime.fromisoformat(event_date_raw)
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
    except ValueError:
        flash("Invalid event date and time format.", "danger")
        return redirect(url_for("admin.manage_events"))

    event.title = title
    event.description = description
    event.event_date = parsed_dt
    event.venue = venue
    event.organizer = organizer
    db.session.commit()
    flash("Campus event updated successfully.", "success")
    return redirect(url_for("admin.manage_events"))


@admin_bp.route("/events/<int:event_id>/delete", methods=["POST"])
@admin_required
def delete_event(event_id: int):
    """Delete a campus event."""
    event = db.get_or_404(CampusEvent, event_id)
    db.session.delete(event)
    db.session.commit()
    flash("Campus event deleted.", "info")
    return redirect(url_for("admin.manage_events"))


# ---------------------------------------------------------------------------
# Timetable Management
# ---------------------------------------------------------------------------
@admin_bp.route("/timetable", methods=["GET", "POST"])
@admin_required
def manage_timetable():
    """List, filter, and create timetable entries."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    days = current_app.config["DAYS_OF_WEEK"]

    if request.method == "POST":
        department = request.form.get("department", "").strip()
        semester_raw = request.form.get("semester", "").strip()
        day = request.form.get("day", "").strip()
        subject = request.form.get("subject", "").strip()
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()
        room = request.form.get("room", "").strip()

        if not all([department, semester_raw, day, subject, start_time, end_time, room]):
            flash("All timetable fields are required.", "danger")
            return redirect(url_for("admin.manage_timetable"))

        try:
            semester = int(semester_raw)
            if not 1 <= semester <= 8:
                raise ValueError
        except ValueError:
            flash("Semester must be between 1 and 8.", "danger")
            return redirect(url_for("admin.manage_timetable"))

        entry = Timetable(
            department=department,
            semester=semester,
            day=day,
            subject=subject,
            start_time=start_time,
            end_time=end_time,
            room=room,
        )
        db.session.add(entry)
        db.session.commit()
        flash("Timetable entry added.", "success")
        return redirect(url_for("admin.manage_timetable"))

    entries = Timetable.query.order_by(
        asc(Timetable.department),
        asc(Timetable.semester),
        asc(Timetable.day),
        asc(Timetable.start_time),
    ).all()
    return render_template(
        "admin/manage_timetable.html",
        entries=entries,
        departments=departments,
        days=days,
    )


@admin_bp.route("/timetable/<int:entry_id>/edit", methods=["POST"])
@admin_required
def edit_timetable(entry_id: int):
    """Update an existing timetable entry."""
    entry = db.get_or_404(Timetable, entry_id)
    department = request.form.get("department", "").strip()
    semester_raw = request.form.get("semester", "").strip()
    day = request.form.get("day", "").strip()
    subject = request.form.get("subject", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    room = request.form.get("room", "").strip()

    if not all([department, semester_raw, day, subject, start_time, end_time, room]):
        flash("All timetable fields are required.", "danger")
        return redirect(url_for("admin.manage_timetable"))

    try:
        semester = int(semester_raw)
        if not 1 <= semester <= 8:
            raise ValueError
    except ValueError:
        flash("Semester must be between 1 and 8.", "danger")
        return redirect(url_for("admin.manage_timetable"))

    entry.department = department
    entry.semester = semester
    entry.day = day
    entry.subject = subject
    entry.start_time = start_time
    entry.end_time = end_time
    entry.room = room
    db.session.commit()
    flash("Timetable entry updated.", "success")
    return redirect(url_for("admin.manage_timetable"))


@admin_bp.route("/timetable/<int:entry_id>/delete", methods=["POST"])
@admin_required
def delete_timetable(entry_id: int):
    """Delete a timetable entry."""
    entry = db.get_or_404(Timetable, entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash("Timetable entry deleted.", "info")
    return redirect(url_for("admin.manage_timetable"))


# ---------------------------------------------------------------------------
# Examination Schedule Management
# ---------------------------------------------------------------------------
@admin_bp.route("/exams", methods=["GET", "POST"])
@admin_required
def manage_exams():
    """List and create examination schedules."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        exam_date_raw = request.form.get("exam_date", "").strip()
        exam_time = request.form.get("exam_time", "").strip()
        department = request.form.get("department", "").strip()
        semester_raw = request.form.get("semester", "").strip()
        room = request.form.get("room", "").strip()

        if not all([subject, exam_date_raw, exam_time, department, semester_raw, room]):
            flash("All examination fields are required.", "danger")
            return redirect(url_for("admin.manage_exams"))

        try:
            exam_date = datetime.strptime(exam_date_raw, "%Y-%m-%d").date()
            semester = int(semester_raw)
            if not 1 <= semester <= 8:
                raise ValueError
        except ValueError:
            flash("Invalid exam date or semester.", "danger")
            return redirect(url_for("admin.manage_exams"))

        exam = ExamSchedule(
            subject=subject,
            exam_date=exam_date,
            exam_time=exam_time,
            department=department,
            semester=semester,
            room=room,
        )
        db.session.add(exam)
        notify_students(
            title=f"Exam Scheduled: {subject}",
            message=f"{exam_date.strftime('%d %b %Y')} ({exam_time}) | Room {room}",
            category="Exam",
            department=department,
            semester=semester,
            link=url_for("exams.view_exams"),
        )
        db.session.commit()
        flash("Examination schedule added.", "success")
        return redirect(url_for("admin.manage_exams"))

    exams = ExamSchedule.query.order_by(
        asc(ExamSchedule.exam_date), asc(ExamSchedule.exam_time)
    ).all()
    return render_template(
        "admin/manage_exams.html",
        exams=exams,
        departments=departments,
    )


@admin_bp.route("/exams/<int:exam_id>/edit", methods=["POST"])
@admin_required
def edit_exam(exam_id: int):
    """Update an existing examination schedule."""
    exam = db.get_or_404(ExamSchedule, exam_id)
    subject = request.form.get("subject", "").strip()
    exam_date_raw = request.form.get("exam_date", "").strip()
    exam_time = request.form.get("exam_time", "").strip()
    department = request.form.get("department", "").strip()
    semester_raw = request.form.get("semester", "").strip()
    room = request.form.get("room", "").strip()

    if not all([subject, exam_date_raw, exam_time, department, semester_raw, room]):
        flash("All examination fields are required.", "danger")
        return redirect(url_for("admin.manage_exams"))

    try:
        exam_date = datetime.strptime(exam_date_raw, "%Y-%m-%d").date()
        semester = int(semester_raw)
        if not 1 <= semester <= 8:
            raise ValueError
    except ValueError:
        flash("Invalid exam date or semester.", "danger")
        return redirect(url_for("admin.manage_exams"))

    exam.subject = subject
    exam.exam_date = exam_date
    exam.exam_time = exam_time
    exam.department = department
    exam.semester = semester
    exam.room = room
    db.session.commit()
    flash("Examination schedule updated.", "success")
    return redirect(url_for("admin.manage_exams"))


@admin_bp.route("/exams/<int:exam_id>/delete", methods=["POST"])
@admin_required
def delete_exam(exam_id: int):
    """Delete an examination schedule."""
    exam = db.get_or_404(ExamSchedule, exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash("Examination schedule deleted.", "info")
    return redirect(url_for("admin.manage_exams"))
