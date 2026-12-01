from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import asc, or_

from app.extensions import db
from app.models import CampusLocation
from app.routes import admin_required
from app.services.storage_service import (
    ALLOWED_IMAGE_EXTENSIONS,
    is_cloud_storage_configured,
    upload_to_cloud,
)

campus_map_bp = Blueprint("campus_map", __name__)

LOCATION_CATEGORIES = [
    "Department",
    "Classroom",
    "Laboratory",
    "Library",
    "Administrative Office",
    "Examination Department",
    "Canteen",
    "Facility",
]


@campus_map_bp.route("/campus-map")
@campus_map_bp.route("/student/campus-map")
@login_required
def view_campus_map():
    """Display interactive campus directory and navigation directions."""
    search_query = request.args.get("q", "").strip()
    selected_category = request.args.get("category", "All").strip()

    query = CampusLocation.query
    if selected_category != "All":
        query = query.filter(CampusLocation.category == selected_category)
    if search_query:
        pat = f"%{search_query}%"
        query = query.filter(
            or_(
                CampusLocation.name.ilike(pat),
                CampusLocation.building.ilike(pat),
                CampusLocation.description.ilike(pat),
            )
        )

    locations = query.order_by(asc(CampusLocation.category), asc(CampusLocation.name)).all()
    map_image = next((loc.map_image_url for loc in locations if loc.map_image_url), None)

    return render_template(
        "student/campus_navigation.html",
        locations=locations,
        categories=LOCATION_CATEGORIES,
        search_query=search_query,
        selected_category=selected_category,
        map_image=map_image,
    )


@campus_map_bp.route("/admin/campus-map", methods=["GET", "POST"])
@admin_required
def manage_campus_map():
    """Admin console to manage campus buildings, rooms, and map images."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "Department").strip()
        building = request.form.get("building", "").strip()
        floor = request.form.get("floor", "").strip()
        description = request.form.get("description", "").strip()
        timings = request.form.get("timings", "").strip()
        map_url_input = request.form.get("map_image_url", "").strip()

        if not all([name, building, floor, description]):
            flash("Location name, building, floor, and description are required.", "danger")
            return redirect(url_for("campus_map.manage_campus_map"))

        cloud_url, upload_note = upload_to_cloud(
            request.files.get("map_image_file"),
            folder="smart_campus/maps",
            allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
        )
        final_map_url = cloud_url or (map_url_input if map_url_input.startswith("http") else None)

        db.session.add(
            CampusLocation(
                name=name,
                category=category,
                building=building,
                floor=floor,
                description=description,
                timings=timings or None,
                map_image_url=final_map_url,
            )
        )
        db.session.commit()
        flash(f"Campus location '{name}' added.", "success")
        if upload_note:
            flash(upload_note, "info")
        return redirect(url_for("campus_map.manage_campus_map"))

    locations = CampusLocation.query.order_by(asc(CampusLocation.category), asc(CampusLocation.name)).all()
    return render_template(
        "admin/manage_campus_map.html",
        locations=locations,
        categories=LOCATION_CATEGORIES,
        cloud_enabled=is_cloud_storage_configured(),
    )


@campus_map_bp.route("/admin/campus-map/<int:location_id>/edit", methods=["POST"])
@admin_required
def edit_location(location_id: int):
    """Update a campus location entry."""
    loc = db.get_or_404(CampusLocation, location_id)
    loc.name = request.form.get("name", loc.name).strip()
    loc.category = request.form.get("category", loc.category).strip()
    loc.building = request.form.get("building", loc.building).strip()
    loc.floor = request.form.get("floor", loc.floor).strip()
    loc.description = request.form.get("description", loc.description).strip()
    loc.timings = request.form.get("timings", "").strip() or None
    map_url_input = request.form.get("map_image_url", "").strip()
    if map_url_input:
        loc.map_image_url = map_url_input
    db.session.commit()
    flash("Campus location updated.", "success")
    return redirect(url_for("campus_map.manage_campus_map"))


@campus_map_bp.route("/admin/campus-map/<int:location_id>/delete", methods=["POST"])
@admin_required
def delete_location(location_id: int):
    """Delete a campus location entry."""
    loc = db.get_or_404(CampusLocation, location_id)
    db.session.delete(loc)
    db.session.commit()
    flash("Campus location deleted.", "info")
    return redirect(url_for("campus_map.manage_campus_map"))
