from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import asc, desc, or_

from app.extensions import db
from app.models import Book, Notice
from app.routes import admin_required

library_bp = Blueprint("library", __name__)


@library_bp.route("/library")
@library_bp.route("/student/library")
@login_required
def view_library():
    """Digital Library catalog search by title, author, or subject + library notices."""
    search_query = request.args.get("q", "").strip()
    subject_filter = request.args.get("subject", "").strip()
    availability_filter = request.args.get("availability", "all").strip()

    query = Book.query
    if subject_filter:
        query = query.filter(Book.subject.ilike(f"%{subject_filter}%"))
    if availability_filter == "available":
        query = query.filter(Book.available_copies > 0)
    if search_query:
        pat = f"%{search_query}%"
        query = query.filter(
            or_(
                Book.title.ilike(pat),
                Book.author.ilike(pat),
                Book.subject.ilike(pat),
                Book.description.ilike(pat),
            )
        )

    books = query.order_by(asc(Book.title)).all()
    subjects = [
        row[0]
        for row in db.session.query(Book.subject).distinct().order_by(asc(Book.subject)).all()
    ]
    library_notices = (
        Notice.query.filter(
            or_(
                Notice.title.ilike("%library%"),
                Notice.description.ilike("%library%"),
            )
        )
        .order_by(desc(Notice.created_at))
        .limit(3)
        .all()
    )

    return render_template(
        "student/library.html",
        books=books,
        subjects=subjects,
        library_notices=library_notices,
        search_query=search_query,
        subject_filter=subject_filter,
        availability_filter=availability_filter,
    )


@library_bp.route("/admin/library", methods=["GET", "POST"])
@admin_required
def manage_library():
    """Admin Digital Library catalog management."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        subject = request.form.get("subject", "").strip()
        isbn = request.form.get("isbn", "").strip()
        department = request.form.get("department", "Computer Science").strip()
        description = request.form.get("description", "").strip()
        total_raw = request.form.get("total_copies", "5").strip()
        avail_raw = request.form.get("available_copies", "5").strip()
        resource_url = request.form.get("resource_url", "").strip()

        if not all([title, author, subject, description]):
            flash("Title, author, subject, and description are required.", "danger")
            return redirect(url_for("library.manage_library"))

        try:
            total_copies = max(0, int(total_raw))
            available_copies = max(0, min(total_copies, int(avail_raw)))
        except ValueError:
            flash("Invalid copy count values.", "danger")
            return redirect(url_for("library.manage_library"))

        db.session.add(
            Book(
                title=title,
                author=author,
                subject=subject,
                isbn=isbn or None,
                department=department,
                description=description,
                total_copies=total_copies,
                available_copies=available_copies,
                resource_url=resource_url or None,
            )
        )
        db.session.commit()
        flash(f"Book '{title}' added to Digital Library.", "success")
        return redirect(url_for("library.manage_library"))

    books = Book.query.order_by(asc(Book.title)).all()
    return render_template(
        "admin/manage_library.html",
        books=books,
        departments=departments,
    )


@library_bp.route("/admin/library/<int:book_id>/edit", methods=["POST"])
@admin_required
def edit_book(book_id: int):
    """Update book details and copy availability."""
    book = db.get_or_404(Book, book_id)
    book.title = request.form.get("title", book.title).strip()
    book.author = request.form.get("author", book.author).strip()
    book.subject = request.form.get("subject", book.subject).strip()
    book.isbn = request.form.get("isbn", "").strip() or None
    book.department = request.form.get("department", book.department).strip()
    book.description = request.form.get("description", book.description).strip()
    book.resource_url = request.form.get("resource_url", "").strip() or None
    try:
        total_copies = max(0, int(request.form.get("total_copies", book.total_copies)))
        available_copies = max(0, min(total_copies, int(request.form.get("available_copies", book.available_copies))))
    except ValueError:
        flash("Invalid copy counts.", "danger")
        return redirect(url_for("library.manage_library"))

    book.total_copies = total_copies
    book.available_copies = available_copies
    db.session.commit()
    flash("Book details updated.", "success")
    return redirect(url_for("library.manage_library"))


@library_bp.route("/admin/library/<int:book_id>/delete", methods=["POST"])
@admin_required
def delete_book(book_id: int):
    """Remove a book from the Digital Library."""
    book = db.get_or_404(Book, book_id)
    db.session.delete(book)
    db.session.commit()
    flash("Book removed from catalog.", "info")
    return redirect(url_for("library.manage_library"))
