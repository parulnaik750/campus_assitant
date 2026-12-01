from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc, or_

from app.extensions import db
from app.models import LostFoundItem
from app.routes import admin_required
from app.services.storage_service import (
    ALLOWED_IMAGE_EXTENSIONS,
    is_cloud_storage_configured,
    upload_to_cloud,
)

lost_found_bp = Blueprint("lost_found", __name__)

LOST_FOUND_CATEGORIES = [
    "Electronics",
    "ID & Documents",
    "Books & Notes",
    "Keys & Wallets",
    "Accessories",
    "Other",
]


@lost_found_bp.route("/lost-found", methods=["GET", "POST"])
@lost_found_bp.route("/student/lost-found", methods=["GET", "POST"])
@login_required
def view_lost_found():
    """Student/Campus Lost & Found board with reporting, search, and category filter."""
    if request.method == "POST":
        item_type = request.form.get("item_type", "Lost").strip()
        if item_type not in {"Lost", "Found"}:
            item_type = "Lost"
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "Other").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        item_date_raw = request.form.get("item_date", "").strip()
        contact_info = request.form.get("contact_info", "").strip()
        image_url_input = request.form.get("image_url", "").strip()

        if not all([title, description, location, item_date_raw]):
            flash("Title, description, location, and date are required.", "danger")
            return redirect(url_for("lost_found.view_lost_found"))

        try:
            item_date = datetime.strptime(item_date_raw, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid item date.", "danger")
            return redirect(url_for("lost_found.view_lost_found"))

        uploaded_url, upload_note = upload_to_cloud(
            request.files.get("image_file"),
            folder="smart_campus/lost_found",
            allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
        )
        final_image_url = uploaded_url or (image_url_input if image_url_input.startswith("http") else None)

        item = LostFoundItem(
            user_id=current_user.id,
            item_type=item_type,
            title=title,
            category=category,
            description=description,
            location=location,
            item_date=item_date,
            contact_info=contact_info or current_user.email,
            image_url=final_image_url,
            status="Open",
        )
        db.session.add(item)
        db.session.commit()

        flash(f"{item_type} item report submitted successfully.", "success")
        if upload_note:
            flash(upload_note, "info")
        return redirect(url_for("lost_found.view_lost_found"))

    search_query = request.args.get("q", "").strip()
    selected_category = request.args.get("category", "All").strip()
    selected_type = request.args.get("type", "All").strip()

    query = LostFoundItem.query
    if selected_category and selected_category != "All":
        query = query.filter(LostFoundItem.category == selected_category)
    if selected_type in {"Lost", "Found"}:
        query = query.filter(LostFoundItem.item_type == selected_type)
    if search_query:
        pattern = f"%{search_query}%"
        query = query.filter(
            or_(
                LostFoundItem.title.ilike(pattern),
                LostFoundItem.description.ilike(pattern),
                LostFoundItem.location.ilike(pattern),
            )
        )

    items = query.order_by(desc(LostFoundItem.created_at)).all()
    return render_template(
        "student/lost_found.html",
        items=items,
        categories=LOST_FOUND_CATEGORIES,
        search_query=search_query,
        selected_category=selected_category,
        selected_type=selected_type,
        today_str=datetime.now().strftime("%Y-%m-%d"),
        cloud_enabled=is_cloud_storage_configured(),
    )


@lost_found_bp.route("/admin/lost-found", methods=["GET"])
@admin_required
def manage_lost_found():
    """Admin moderation view for all Lost and Found reports."""
    status_filter = request.args.get("status", "All").strip()
    category_filter = request.args.get("category", "All").strip()

    query = LostFoundItem.query
    if status_filter in {"Open", "Recovered"}:
        query = query.filter(LostFoundItem.status == status_filter)
    if category_filter != "All":
        query = query.filter(LostFoundItem.category == category_filter)

    items = query.order_by(desc(LostFoundItem.created_at)).all()
    return render_template(
        "admin/manage_lost_found.html",
        items=items,
        categories=LOST_FOUND_CATEGORIES,
        status_filter=status_filter,
        category_filter=category_filter,
    )


@lost_found_bp.route("/admin/lost-found/<int:item_id>/recover", methods=["POST"])
@admin_required
def mark_recovered(item_id: int):
    """Mark a Lost & Found report as recovered."""
    item = db.get_or_404(LostFoundItem, item_id)
    item.status = "Recovered"
    db.session.commit()
    flash(f"Marked '{item.title}' as Recovered.", "success")
    return redirect(url_for("lost_found.manage_lost_found"))


@lost_found_bp.route("/admin/lost-found/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_item(item_id: int):
    """Delete an inappropriate or duplicate Lost & Found report."""
    item = db.get_or_404(LostFoundItem, item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Lost & Found report deleted.", "info")
    return redirect(url_for("lost_found.manage_lost_found"))
