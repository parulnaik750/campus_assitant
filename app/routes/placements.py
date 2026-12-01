from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import asc, or_

from app.extensions import db
from app.models import Company, Internship, Placement
from app.routes import admin_required
from app.services.notification_service import notify_students

placements_bp = Blueprint("placements", __name__)


@placements_bp.route("/placements")
@placements_bp.route("/student/placements")
@login_required
def view_placements():
    """Student Placement & Internship portal with company, dept, and eligibility filters."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]
    search_query = request.args.get("q", "").strip()
    dept_filter = request.args.get("department", "").strip()
    eligibility_filter = request.args.get("eligibility", "").strip()

    p_query = Placement.query.join(Company)
    i_query = Internship.query.join(Company)

    if dept_filter:
        p_query = p_query.filter(
            or_(Placement.department.ilike(f"%{dept_filter}%"), Placement.department.ilike("%All%"))
        )
        i_query = i_query.filter(
            or_(Internship.department.ilike(f"%{dept_filter}%"), Internship.department.ilike("%All%"))
        )

    if eligibility_filter:
        p_query = p_query.filter(Placement.eligibility.ilike(f"%{eligibility_filter}%"))
        i_query = i_query.filter(Internship.eligibility.ilike(f"%{eligibility_filter}%"))

    if search_query:
        pat = f"%{search_query}%"
        p_query = p_query.filter(
            or_(Company.name.ilike(pat), Placement.role_title.ilike(pat), Placement.description.ilike(pat))
        )
        i_query = i_query.filter(
            or_(Company.name.ilike(pat), Internship.role_title.ilike(pat), Internship.description.ilike(pat))
        )

    placements = p_query.order_by(asc(Placement.deadline)).all()
    internships = i_query.order_by(asc(Internship.deadline)).all()
    today_date = datetime.now().date()

    return render_template(
        "student/placements.html",
        placements=placements,
        internships=internships,
        departments=departments,
        search_query=search_query,
        dept_filter=dept_filter,
        eligibility_filter=eligibility_filter,
        today_date=today_date,
    )


@placements_bp.route("/admin/placements", methods=["GET", "POST"])
@admin_required
def manage_placements():
    """Admin console to manage partner companies, placements, and internships."""
    departments = current_app.config["DEFAULT_DEPARTMENTS"]

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "add_company":
            name = request.form.get("name", "").strip()
            industry = request.form.get("industry", "Technology").strip()
            website = request.form.get("website", "").strip()
            location = request.form.get("location", "").strip()
            description = request.form.get("description", "").strip()

            if not name:
                flash("Company name is required.", "danger")
                return redirect(url_for("placements.manage_placements"))
            if Company.query.filter(Company.name.ilike(name)).first():
                flash("Company already exists.", "warning")
                return redirect(url_for("placements.manage_placements"))

            db.session.add(
                Company(
                    name=name,
                    industry=industry,
                    website=website or None,
                    location=location or None,
                    description=description or None,
                )
            )
            db.session.commit()
            flash(f"Company '{name}' added.", "success")
            return redirect(url_for("placements.manage_placements"))

        if action == "add_placement":
            company_id_raw = request.form.get("company_id", "").strip()
            role_title = request.form.get("role_title", "").strip()
            department = request.form.get("department", "All Departments").strip()
            eligibility = request.form.get("eligibility", "").strip()
            salary_package = request.form.get("salary_package", "").strip()
            deadline_raw = request.form.get("deadline", "").strip()
            apply_link = request.form.get("apply_link", "").strip()
            description = request.form.get("description", "").strip()

            try:
                company_id = int(company_id_raw)
                deadline = datetime.strptime(deadline_raw, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid company or deadline date.", "danger")
                return redirect(url_for("placements.manage_placements"))

            if not all([role_title, eligibility, salary_package]):
                flash("Role title, eligibility, and package are required.", "danger")
                return redirect(url_for("placements.manage_placements"))

            company = db.get_or_404(Company, company_id)
            db.session.add(
                Placement(
                    company_id=company.id,
                    role_title=role_title,
                    department=department,
                    eligibility=eligibility,
                    salary_package=salary_package,
                    deadline=deadline,
                    apply_link=apply_link or None,
                    description=description or None,
                )
            )
            notify_students(
                title=f"New Placement: {company.name} ({role_title})",
                message=f"Package: {salary_package} | Eligibility: {eligibility} | Deadline: {deadline.strftime('%d %b %Y')}",
                category="Placement",
                link=url_for("placements.view_placements"),
            )
            db.session.commit()
            flash("Placement opportunity added and students notified.", "success")
            return redirect(url_for("placements.manage_placements"))

        if action == "add_internship":
            company_id_raw = request.form.get("company_id", "").strip()
            role_title = request.form.get("role_title", "").strip()
            department = request.form.get("department", "All Departments").strip()
            eligibility = request.form.get("eligibility", "").strip()
            stipend = request.form.get("stipend", "").strip()
            duration = request.form.get("duration", "6 Months").strip()
            deadline_raw = request.form.get("deadline", "").strip()
            apply_link = request.form.get("apply_link", "").strip()
            description = request.form.get("description", "").strip()

            try:
                company_id = int(company_id_raw)
                deadline = datetime.strptime(deadline_raw, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid company or deadline date.", "danger")
                return redirect(url_for("placements.manage_placements"))

            if not all([role_title, eligibility, stipend]):
                flash("Role title, eligibility, and stipend are required.", "danger")
                return redirect(url_for("placements.manage_placements"))

            company = db.get_or_404(Company, company_id)
            db.session.add(
                Internship(
                    company_id=company.id,
                    role_title=role_title,
                    department=department,
                    eligibility=eligibility,
                    stipend=stipend,
                    duration=duration,
                    deadline=deadline,
                    apply_link=apply_link or None,
                    description=description or None,
                )
            )
            notify_students(
                title=f"New Internship: {company.name} ({role_title})",
                message=f"Stipend: {stipend} ({duration}) | Deadline: {deadline.strftime('%d %b %Y')}",
                category="Placement",
                link=url_for("placements.view_placements"),
            )
            db.session.commit()
            flash("Internship opportunity added and students notified.", "success")
            return redirect(url_for("placements.manage_placements"))

    companies = Company.query.order_by(asc(Company.name)).all()
    placements = Placement.query.order_by(asc(Placement.deadline)).all()
    internships = Internship.query.order_by(asc(Internship.deadline)).all()

    return render_template(
        "admin/manage_placements.html",
        companies=companies,
        placements=placements,
        internships=internships,
        departments=departments,
    )


@placements_bp.route("/admin/placements/placement/<int:item_id>/edit", methods=["POST"])
@admin_required
def edit_placement(item_id: int):
    """Update an existing placement opportunity."""
    item = db.get_or_404(Placement, item_id)
    item.role_title = request.form.get("role_title", item.role_title).strip()
    item.department = request.form.get("department", item.department).strip()
    item.eligibility = request.form.get("eligibility", item.eligibility).strip()
    item.salary_package = request.form.get("salary_package", item.salary_package).strip()
    item.apply_link = request.form.get("apply_link", "").strip() or None
    deadline_raw = request.form.get("deadline", "").strip()
    try:
        if deadline_raw:
            item.deadline = datetime.strptime(deadline_raw, "%Y-%m-%d").date()
    except ValueError:
        flash("Invalid deadline date.", "danger")
        return redirect(url_for("placements.manage_placements"))
    db.session.commit()
    flash("Placement updated.", "success")
    return redirect(url_for("placements.manage_placements"))


@placements_bp.route("/admin/placements/placement/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_placement(item_id: int):
    """Delete a placement opportunity."""
    item = db.get_or_404(Placement, item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Placement opportunity deleted.", "info")
    return redirect(url_for("placements.manage_placements"))


@placements_bp.route("/admin/placements/internship/<int:item_id>/edit", methods=["POST"])
@admin_required
def edit_internship(item_id: int):
    """Update an existing internship opportunity."""
    item = db.get_or_404(Internship, item_id)
    item.role_title = request.form.get("role_title", item.role_title).strip()
    item.department = request.form.get("department", item.department).strip()
    item.eligibility = request.form.get("eligibility", item.eligibility).strip()
    item.stipend = request.form.get("stipend", item.stipend).strip()
    item.duration = request.form.get("duration", item.duration).strip()
    item.apply_link = request.form.get("apply_link", "").strip() or None
    deadline_raw = request.form.get("deadline", "").strip()
    try:
        if deadline_raw:
            item.deadline = datetime.strptime(deadline_raw, "%Y-%m-%d").date()
    except ValueError:
        flash("Invalid deadline date.", "danger")
        return redirect(url_for("placements.manage_placements"))
    db.session.commit()
    flash("Internship updated.", "success")
    return redirect(url_for("placements.manage_placements"))


@placements_bp.route("/admin/placements/internship/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_internship(item_id: int):
    """Delete an internship opportunity."""
    item = db.get_or_404(Internship, item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Internship opportunity deleted.", "info")
    return redirect(url_for("placements.manage_placements"))
