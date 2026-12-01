import importlib
import os
from datetime import date, datetime, timedelta, timezone

import click
from flask import Flask, jsonify, render_template, request
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from config import config_by_name, get_config_name
from app.extensions import csrf, db, login_manager, migrate
from app.routes import register_blueprints


_APP_DIR = os.path.dirname(os.path.abspath(__file__))


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    resolved_name = config_name or get_config_name()
    app = Flask(
        __name__,
        root_path=_APP_DIR,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_by_name[resolved_name])

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so SQLAlchemy / Flask-Migrate detects all tables
    importlib.import_module("app.models")

    register_blueprints(app)
    _register_error_handlers(app)
    _register_health_route(app)
    _register_cli_commands(app)

    @app.context_processor
    def inject_globals():
        unread_count = 0
        try:
            from flask_login import current_user
            from app.models import Notification

            if current_user.is_authenticated and app.config.get("DB_CONFIGURED"):
                unread_count = Notification.query.filter_by(
                    user_id=current_user.id, is_read=False
                ).count()
        except Exception:
            unread_count = 0

        return {
            "campus_name": app.config.get("CAMPUS_NAME", "Smart Campus Assistant"),
            "current_year": datetime.now().year,
            "db_configured": app.config.get("DB_CONFIGURED", False),
            "unread_notification_count": unread_count,
        }

    return app


def seed_campus_data(admin_user=None) -> dict[str, int]:
    """Populate realistic multi-department college data for empty tables."""
    from app.models import (
        FAQ,
        Assignment,
        Attendance,
        AttendanceRecord,
        Book,
        CampusEvent,
        CampusLocation,
        Company,
        ExamSchedule,
        Feedback,
        Internship,
        LostFoundItem,
        Notice,
        Notification,
        Placement,
        SupportTicket,
        TicketResponse,
        Timetable,
        User,
    )

    counts = {
        "users": 0,
        "timetables": 0,
        "exams": 0,
        "notices": 0,
        "events": 0,
        "faqs": 0,
        "attendance": 0,
        "lost_found": 0,
        "placements": 0,
        "assignments": 0,
        "books": 0,
        "locations": 0,
    }

    if admin_user is None:
        admin_email = os.environ.get("ADMIN_EMAIL", "admin@campus.edu").lower()
        admin_user = User.query.filter_by(email=admin_email).first()
        if not admin_user:
            admin_user = User(
                name=os.environ.get("ADMIN_NAME", "Campus Administrator"),
                email=admin_email,
                roll_number=None,
                department="Administration",
                semester=None,
                role="admin",
            )
            admin_user.set_password(os.environ.get("ADMIN_PASSWORD", "Admin@12345"))
            db.session.add(admin_user)
            db.session.flush()
            counts["users"] += 1

    demo_students = [
        ("Aarav Sharma", "student@campus.edu", "CS2024001", "Computer Science", 5, "Student@123"),
        ("Ananya Verma", "it.student@campus.edu", "IT2024014", "Information Technology", 5, "Student@123"),
        ("Rohan Mehta", "ai.student@campus.edu", "AI2024008", "Artificial Intelligence & Data Science", 5, "Student@123"),
    ]
    for name, email, roll, dept, sem, pw in demo_students:
        if not User.query.filter_by(email=email).first():
            stu = User(
                name=name,
                email=email,
                roll_number=roll,
                department=dept,
                semester=sem,
                role="student",
            )
            stu.set_password(pw)
            db.session.add(stu)
            counts["users"] += 1

    if not User.query.filter_by(email="teacher@campus.edu").first():
        teacher = User(
            name="Prof. Vikram Joshi",
            email="teacher@campus.edu",
            roll_number="FAC-CS-101",
            department="Computer Science",
            semester=None,
            role="teacher",
        )
        teacher.set_password("Teacher@123")
        db.session.add(teacher)
        counts["users"] += 1

    if Timetable.query.count() == 0:
        sample_timetable = [
            # Computer Science - Semester 5
            ("Computer Science", 5, "Monday", "Database Management Systems (CS501)", "09:00 AM", "10:00 AM", "CS-301"),
            ("Computer Science", 5, "Monday", "Artificial Intelligence (CS502)", "10:15 AM", "11:15 AM", "CS-302"),
            ("Computer Science", 5, "Monday", "Web Engineering & Cloud Lab", "11:30 AM", "01:30 PM", "Lab-2"),
            ("Computer Science", 5, "Tuesday", "Operating Systems (CS503)", "09:00 AM", "10:00 AM", "CS-301"),
            ("Computer Science", 5, "Tuesday", "Computer Networks (CS504)", "10:15 AM", "11:15 AM", "CS-304"),
            ("Computer Science", 5, "Tuesday", "Aptitude & Placement Training", "02:00 PM", "03:30 PM", "Seminar Hall 1"),
            ("Computer Science", 5, "Wednesday", "Software Engineering (CS505)", "09:00 AM", "10:00 AM", "CS-303"),
            ("Computer Science", 5, "Wednesday", "Database Management Systems (CS501)", "10:15 AM", "11:15 AM", "CS-301"),
            ("Computer Science", 5, "Wednesday", "AI & Python NLP Practical", "11:30 AM", "01:30 PM", "AI-Lab"),
            ("Computer Science", 5, "Thursday", "Operating Systems (CS503)", "09:00 AM", "10:00 AM", "CS-301"),
            ("Computer Science", 5, "Thursday", "Computer Networks (CS504)", "10:15 AM", "11:15 AM", "CS-304"),
            ("Computer Science", 5, "Thursday", "DBMS Practical Lab", "02:00 PM", "04:00 PM", "Lab-1"),
            ("Computer Science", 5, "Friday", "Artificial Intelligence (CS502)", "09:00 AM", "10:00 AM", "CS-302"),
            ("Computer Science", 5, "Friday", "Software Engineering (CS505)", "10:15 AM", "11:15 AM", "CS-303"),
            ("Computer Science", 5, "Friday", "Operating Systems Lab", "11:30 AM", "01:30 PM", "Lab-1"),
            ("Computer Science", 5, "Saturday", "Minor Project Mentoring & Review", "10:00 AM", "12:30 PM", "Innovation Hub"),

            # Computer Science - Semester 3
            ("Computer Science", 3, "Monday", "Data Structures & Algorithms (CS301)", "09:00 AM", "10:00 AM", "CS-201"),
            ("Computer Science", 3, "Monday", "Discrete Mathematics (CS302)", "10:15 AM", "11:15 AM", "CS-202"),
            ("Computer Science", 3, "Tuesday", "Object-Oriented Programming (CS303)", "09:00 AM", "10:00 AM", "CS-201"),
            ("Computer Science", 3, "Tuesday", "Data Structures Lab", "11:30 AM", "01:30 PM", "Lab-3"),
            ("Computer Science", 3, "Wednesday", "Digital Logic Design (CS304)", "09:00 AM", "10:00 AM", "CS-203"),
            ("Computer Science", 3, "Thursday", "Python Programming Workshop", "10:15 AM", "12:15 PM", "Lab-2"),
            ("Computer Science", 3, "Friday", "Computer Organization (CS305)", "09:00 AM", "10:00 AM", "CS-201"),
            ("Computer Science", 3, "Saturday", "Technical Club & Coding Practice", "10:00 AM", "12:00 PM", "CS-204"),

            # Information Technology - Semester 5
            ("Information Technology", 5, "Monday", "Full-Stack Web Development (IT501)", "09:00 AM", "10:00 AM", "IT-201"),
            ("Information Technology", 5, "Monday", "Information Security (IT502)", "10:15 AM", "11:15 AM", "IT-202"),
            ("Information Technology", 5, "Tuesday", "Cloud Infrastructure & DevOps (IT503)", "09:00 AM", "10:00 AM", "IT-201"),
            ("Information Technology", 5, "Tuesday", "Web & API Security Lab", "11:30 AM", "01:30 PM", "IT-Lab 1"),
            ("Information Technology", 5, "Wednesday", "Database Systems (IT504)", "09:00 AM", "10:00 AM", "IT-203"),
            ("Information Technology", 5, "Thursday", "Mobile App Engineering (IT505)", "10:15 AM", "11:15 AM", "IT-202"),
            ("Information Technology", 5, "Friday", "Cloud Deployment Practical", "11:30 AM", "01:30 PM", "IT-Lab 2"),
            ("Information Technology", 5, "Saturday", "Minor Project Sprint Review", "10:00 AM", "12:00 PM", "Innovation Hub"),

            # Artificial Intelligence & Data Science - Semester 5
            ("Artificial Intelligence & Data Science", 5, "Monday", "Machine Learning Foundations (AI501)", "09:00 AM", "10:00 AM", "AI-101"),
            ("Artificial Intelligence & Data Science", 5, "Monday", "Natural Language Processing (AI502)", "10:15 AM", "11:15 AM", "AI-102"),
            ("Artificial Intelligence & Data Science", 5, "Tuesday", "Deep Learning & Neural Nets (AI503)", "09:00 AM", "10:00 AM", "AI-101"),
            ("Artificial Intelligence & Data Science", 5, "Tuesday", "NLP & Data Science Lab", "11:30 AM", "01:30 PM", "AI-Lab"),
            ("Artificial Intelligence & Data Science", 5, "Wednesday", "Big Data Analytics (AI504)", "09:00 AM", "10:00 AM", "AI-103"),
            ("Artificial Intelligence & Data Science", 5, "Thursday", "Statistical Modeling (AI505)", "10:15 AM", "11:15 AM", "AI-102"),
            ("Artificial Intelligence & Data Science", 5, "Friday", "Machine Learning Lab", "11:30 AM", "01:30 PM", "AI-Lab"),
            ("Artificial Intelligence & Data Science", 5, "Saturday", "AI Research Seminar", "10:00 AM", "12:00 PM", "Seminar Hall 2"),

            # Electronics & Communication - Semester 5
            ("Electronics & Communication", 5, "Monday", "Digital Signal Processing (EC501)", "09:00 AM", "10:00 AM", "EC-201"),
            ("Electronics & Communication", 5, "Tuesday", "Microcontrollers & Embedded Systems (EC502)", "10:15 AM", "11:15 AM", "EC-202"),
            ("Electronics & Communication", 5, "Wednesday", "VLSI Design (EC503)", "09:00 AM", "10:00 AM", "EC-201"),
            ("Electronics & Communication", 5, "Thursday", "Embedded & IoT Lab", "11:30 AM", "01:30 PM", "EC-Lab 1"),
            ("Electronics & Communication", 5, "Friday", "Control Systems (EC504)", "09:00 AM", "10:00 AM", "EC-203"),

            # Mechanical Engineering - Semester 5
            ("Mechanical Engineering", 5, "Monday", "Heat & Mass Transfer (ME501)", "09:00 AM", "10:00 AM", "ME-101"),
            ("Mechanical Engineering", 5, "Tuesday", "Machine Design (ME502)", "10:15 AM", "11:15 AM", "ME-102"),
            ("Mechanical Engineering", 5, "Wednesday", "CAD/CAM & Robotics Lab", "11:30 AM", "01:30 PM", "CAD-Lab"),
            ("Mechanical Engineering", 5, "Thursday", "Fluid Machinery (ME503)", "09:00 AM", "10:00 AM", "ME-101"),
            ("Mechanical Engineering", 5, "Friday", "Industrial Engineering (ME504)", "10:15 AM", "11:15 AM", "ME-103"),
        ]
        for dept, sem, day, subj, start, end, room in sample_timetable:
            db.session.add(
                Timetable(
                    department=dept,
                    semester=sem,
                    day=day,
                    subject=subj,
                    start_time=start,
                    end_time=end,
                    room=room,
                )
            )
            counts["timetables"] += 1

    if ExamSchedule.query.count() == 0:
        today = date.today()
        sample_exams = [
            # Computer Science Sem 5
            ("Database Management Systems (CS501)", today + timedelta(days=5), "10:00 AM - 01:00 PM", "Computer Science", 5, "Exam Hall A"),
            ("Artificial Intelligence (CS502)", today + timedelta(days=8), "10:00 AM - 01:00 PM", "Computer Science", 5, "Exam Hall B"),
            ("Operating Systems (CS503)", today + timedelta(days=11), "10:00 AM - 01:00 PM", "Computer Science", 5, "Exam Hall A"),
            ("Computer Networks (CS504)", today + timedelta(days=14), "02:00 PM - 05:00 PM", "Computer Science", 5, "Exam Hall C"),
            ("Software Engineering (CS505)", today + timedelta(days=17), "10:00 AM - 01:00 PM", "Computer Science", 5, "Exam Hall B"),

            # Computer Science Sem 3
            ("Data Structures & Algorithms (CS301)", today + timedelta(days=6), "10:00 AM - 01:00 PM", "Computer Science", 3, "Exam Hall A"),
            ("Discrete Mathematics (CS302)", today + timedelta(days=9), "10:00 AM - 01:00 PM", "Computer Science", 3, "Exam Hall B"),
            ("Object-Oriented Programming (CS303)", today + timedelta(days=12), "02:00 PM - 05:00 PM", "Computer Science", 3, "Exam Hall C"),

            # Information Technology Sem 5
            ("Full-Stack Web Development (IT501)", today + timedelta(days=5), "10:00 AM - 01:00 PM", "Information Technology", 5, "Exam Hall C"),
            ("Information Security (IT502)", today + timedelta(days=9), "10:00 AM - 01:00 PM", "Information Technology", 5, "Exam Hall A"),
            ("Cloud Infrastructure & DevOps (IT503)", today + timedelta(days=13), "02:00 PM - 05:00 PM", "Information Technology", 5, "Exam Hall B"),

            # AI & Data Science Sem 5
            ("Machine Learning Foundations (AI501)", today + timedelta(days=6), "10:00 AM - 01:00 PM", "Artificial Intelligence & Data Science", 5, "Auditorium Block"),
            ("Natural Language Processing (AI502)", today + timedelta(days=10), "10:00 AM - 01:00 PM", "Artificial Intelligence & Data Science", 5, "Exam Hall B"),
            ("Deep Learning & Neural Nets (AI503)", today + timedelta(days=15), "10:00 AM - 01:00 PM", "Artificial Intelligence & Data Science", 5, "Auditorium Block"),

            # ECE & Mechanical Sem 5
            ("Digital Signal Processing (EC501)", today + timedelta(days=7), "10:00 AM - 01:00 PM", "Electronics & Communication", 5, "Exam Hall D"),
            ("Microcontrollers & Embedded Systems (EC502)", today + timedelta(days=11), "02:00 PM - 05:00 PM", "Electronics & Communication", 5, "Exam Hall D"),
            ("Heat & Mass Transfer (ME501)", today + timedelta(days=7), "10:00 AM - 01:00 PM", "Mechanical Engineering", 5, "Mechanical Block Hall"),
            ("Machine Design (ME502)", today + timedelta(days=12), "10:00 AM - 01:00 PM", "Mechanical Engineering", 5, "Mechanical Block Hall"),
        ]
        for subj, ex_date, ex_time, dept, sem, room in sample_exams:
            db.session.add(
                ExamSchedule(
                    subject=subj,
                    exam_date=ex_date,
                    exam_time=ex_time,
                    department=dept,
                    semester=sem,
                    room=room,
                )
            )
            counts["exams"] += 1

    if Notice.query.count() == 0:
        sample_notices = [
            (
                "Semester 5 Minor Project Review & Viva Schedule",
                "All Semester 5 students (CSE, IT, AI&DS) must submit their project report, GitHub link, and live Vercel deployment URL before the project evaluation panel at the Innovation Hub between 10:00 AM and 04:00 PM.",
                "Academic",
            ),
            (
                "End-Semester Examination Form & Admit Card Notice",
                "Students are informed to verify subject codes and download admit cards from the Examination Cell portal. Hall tickets require a minimum 75% attendance clearance from respective department HODs.",
                "Examination",
            ),
            (
                "Campus Placement Drive — Software & Data Analyst Roles",
                "Pre-final and final year students from CSE, IT, AI&DS, and ECE can register at the Training & Placement Office (Room B-202) for the upcoming campus recruitment aptitude test.",
                "Placement",
            ),
            (
                "Merit-cum-Means Scholarship Renewal Applications",
                "Eligible students seeking annual tuition scholarship renewal should submit income certificates and previous semester marksheets at the Student Welfare Office from 10:00 AM to 04:00 PM.",
                "Scholarship",
            ),
            (
                "Central Library Extended Reading Hours During Exams",
                "To support student exam preparation, the Central Library reading hall will remain open until 11:00 PM on weekdays and 08:00 PM on Saturdays throughout the examination month.",
                "Administration",
            ),
            (
                "Annual TechFest 'InnovateX 2026' Registrations Open",
                "Team registrations are open for AI Hackathon, Web Sprint, Robotics Challenge, and UI/UX Designathon. Register with your department coordinator by this Friday.",
                "Events",
            ),
            (
                "Mandatory Anti-Ragging Undertaking & Campus Conduct",
                "All students must complete the annual anti-ragging compliance form at the Dean of Student Affairs office. Any violation can be reported 24/7 via the campus helpline.",
                "Administration",
            ),
            (
                "Scheduled Campus Wi-Fi & Server Maintenance Window",
                "Campus Wi-Fi routers in Academic Block A and Hostel Block 2 will undergo firmware upgrades on Sunday between 06:00 AM and 09:00 AM.",
                "General",
            ),
        ]
        for title, desc, cat in sample_notices:
            db.session.add(
                Notice(
                    title=title,
                    description=desc,
                    category=cat,
                    created_by=admin_user.id,
                )
            )
            counts["notices"] += 1

    if CampusEvent.query.count() == 0:
        now_utc = datetime.now(timezone.utc)
        sample_events = [
            (
                "InnovateX 2026: Annual TechFest & 24-Hr AI Hackathon",
                "Build AI, Web, and Smart Campus solutions in teams of 2-4 with mentorship from industry engineers and alumni.",
                now_utc + timedelta(days=4),
                "Main Auditorium & Innovation Hub",
                "ACM & IEEE Student Chapter",
            ),
            (
                "Full-Stack Flask, Neon PostgreSQL & Vercel Workshop",
                "Hands-on technical bootcamp on building serverless Python web applications and deploying them live on Vercel.",
                now_utc + timedelta(days=9),
                "Seminar Hall 2 (Block A)",
                "Department of Computer Science",
            ),
            (
                "Campus Placement Readiness & Mock Interview Bootcamp",
                "Resume clinic, DSA problem-solving round, and HR interview feedback with senior alumni engineers.",
                now_utc + timedelta(days=14),
                "Placement Cell Conference Hall",
                "Training & Placement Office",
            ),
            (
                "National Robotics, Embedded & IoT Expo",
                "Live hardware demonstrations of autonomous rovers, smart energy meters, and industrial automation prototypes.",
                now_utc + timedelta(days=20),
                "Central Courtyard & EC Block",
                "Robotics & ECE Society",
            ),
            (
                "Cybersecurity Capture The Flag (CTF) Challenge",
                "Test your skills in web security, cryptography, and network forensics in a 6-hour team competition.",
                now_utc + timedelta(days=25),
                "IT Cyber Lab (Block B)",
                "CyberSec Student Guild",
            ),
            (
                "Cultural Evening: Aurora Campus Fest",
                "Annual music, drama, photography exhibition, and student talent showcase open to all departments.",
                now_utc + timedelta(days=30),
                "Open Air Amphitheatre",
                "Cultural Committee",
            ),
        ]
        for title, desc, ev_dt, venue, org in sample_events:
            db.session.add(
                CampusEvent(
                    title=title,
                    description=desc,
                    event_date=ev_dt,
                    venue=venue,
                    organizer=org,
                )
            )
            counts["events"] += 1

    if FAQ.query.count() == 0:
        sample_faqs = [
            (
                "What are the college office timings?",
                "The college administrative office is open Monday to Friday from 9:00 AM to 5:00 PM, and on Saturday from 9:30 AM to 1:30 PM (closed on Sundays and gazetted holidays).",
                "Administration",
                "office timing hours open close admin administration",
            ),
            (
                "What are the central library opening hours?",
                "The Central Library is open Monday to Saturday from 8:30 AM to 8:00 PM (extended to 11:00 PM during examinations). Digital e-library access is available 24/7 with your student ID.",
                "Library",
                "library hours timing books reading room",
            ),
            (
                "What departments are offered at the college?",
                "The college offers programs in Computer Science (CSE), Information Technology (IT), Electronics & Communication (ECE), Mechanical Engineering (ME), Civil Engineering (CE), Electrical Engineering (EE), and Artificial Intelligence & Data Science (AI&DS).",
                "Departments",
                "department branches courses cse it ece mechanical civil ai ds",
            ),
            (
                "What is the minimum attendance requirement for exams?",
                "Students must maintain at least 75% attendance in both theory and practical lab sessions to be eligible to appear in end-semester examinations.",
                "Academic",
                "attendance percentage requirement exam eligibility",
            ),
            (
                "Where is the Examination Cell located and when is it open?",
                "The Examination Cell is located on the Ground Floor of Block A (Room A-104) and operates Monday to Friday from 10:00 AM to 4:00 PM.",
                "Examination",
                "exam cell hall ticket admit card marksheet location timings",
            ),
            (
                "How do I contact the Training and Placement Cell?",
                "The Training & Placement Office is located in Block B, Room B-202, open Monday to Friday from 9:30 AM to 4:30 PM, or via email at placement@campus.edu.",
                "Placement",
                "placement internship job tpo contact career",
            ),
            (
                "What are the hostel and mess timings?",
                "Hostel gates close at 9:30 PM for regular entry. Mess timings are: Breakfast 7:30-9:00 AM, Lunch 12:30-2:00 PM, Snacks 5:00-6:00 PM, and Dinner 7:30-9:30 PM.",
                "Hostel",
                "hostel mess food breakfast lunch dinner gate timings",
            ),
            (
                "How do students connect to Campus Wi-Fi?",
                "Connect to the 'SmartCampus-Secure' SSID and log in using your college roll number and portal password. For Wi-Fi resets, visit the IT Helpdesk in Room B-105.",
                "IT Support",
                "wifi internet password network login helpdesk",
            ),
            (
                "What are the college bus and transport timings?",
                "College buses depart major city pickup points at 7:45 AM to reach campus by 8:45 AM, and return buses depart campus at 5:15 PM Monday through Saturday.",
                "Transport",
                "bus transport route pickup drop timing",
            ),
            (
                "Where can I pay semester fees or apply for scholarships?",
                "Semester fee receipts and scholarship verifications are handled at the Accounts & Student Welfare Counter (Ground Floor, Admin Block) from 10:00 AM to 3:30 PM on weekdays.",
                "Fees & Scholarship",
                "fee fees payment accounts scholarship desk",
            ),
            (
                "How do I get a duplicate student ID card?",
                "Submit a lost-ID application at the Student Helpdesk (Admin Block Room 102) along with a passport photo and Rs. 100 replacement fee. New cards are issued within 3 working days.",
                "Administration",
                "id card duplicate lost replacement",
            ),
            (
                "What are the sports complex and medical room hours?",
                "The Campus Medical Center is open 24/7 for hostelers and 8:30 AM to 6:00 PM for day scholars. The Sports Complex is open 6:00 AM to 9:00 AM and 4:00 PM to 8:00 PM.",
                "Campus Facilities",
                "sports gym ground medical health clinic doctor",
            ),
        ]
        for q, a, cat, kw in sample_faqs:
            db.session.add(FAQ(question=q, answer=a, category=cat, keywords=kw))
            counts["faqs"] += 1

    # Seed Attendance for default CS Sem 5 student
    primary_student = User.query.filter_by(email="student@campus.edu").first()
    if primary_student and Attendance.query.count() == 0:
        sample_att = [
            ("Database Management Systems (CS501)", 24, 21),
            ("Artificial Intelligence (CS502)", 22, 19),
            ("Operating Systems (CS503)", 20, 14),  # 70% -> triggers low attendance warning
            ("Computer Networks (CS504)", 18, 16),
            ("Software Engineering (CS505)", 16, 15),
        ]
        for subj, total_c, att_c in sample_att:
            att = Attendance(
                student_id=primary_student.id,
                department=primary_student.department,
                semester=primary_student.semester or 5,
                subject=subj,
                total_classes=total_c,
                attended_classes=att_c,
            )
            db.session.add(att)
            db.session.flush()
            db.session.add(
                AttendanceRecord(
                    attendance_id=att.id,
                    student_id=primary_student.id,
                    date=date.today() - timedelta(days=1),
                    status="Present" if att_c / total_c >= 0.75 else "Absent",
                    remarks="Regular Lecture",
                    marked_by=admin_user.id,
                )
            )
            counts["attendance"] += 1

    # Seed Lost & Found
    if primary_student and LostFoundItem.query.count() == 0:
        db.session.add_all(
            [
                LostFoundItem(
                    user_id=primary_student.id,
                    item_type="Lost",
                    title="Silver Scientific Calculator (Casio fx-991EX)",
                    category="Electronics",
                    description="Left on desk #12 in CS-301 after DBMS morning lecture.",
                    location="Academic Block A, Room CS-301",
                    item_date=date.today() - timedelta(days=2),
                    contact_info="student@campus.edu",
                    status="Open",
                ),
                LostFoundItem(
                    user_id=admin_user.id,
                    item_type="Found",
                    title="Blue Metal Water Bottle & USB Flash Drive",
                    category="Accessories",
                    description="Found near the Central Library reading hall entrance. Collect from Admin Helpdesk.",
                    location="Central Library Ground Floor",
                    item_date=date.today() - timedelta(days=1),
                    contact_info="helpdesk@campus.edu",
                    status="Open",
                ),
            ]
        )
        counts["lost_found"] += 2

    # Seed Companies, Placements & Internships
    if Company.query.count() == 0:
        c1 = Company(
            name="TechNova Systems",
            industry="Cloud & Enterprise Software",
            website="https://example.com/technova",
            location="Bengaluru / Hybrid",
            description="Leading cloud-native SaaS engineering company.",
        )
        c2 = Company(
            name="DataPulse AI",
            industry="Artificial Intelligence & Analytics",
            website="https://example.com/datapulse",
            location="Hyderabad / Remote",
            description="Applied machine learning and enterprise NLP products.",
        )
        db.session.add_all([c1, c2])
        db.session.flush()

        db.session.add_all(
            [
                Placement(
                    company_id=c1.id,
                    role_title="Associate Software Engineer (Python / Cloud)",
                    department="Computer Science",
                    eligibility="B.Tech CSE / IT / AI&DS | Min 7.0 CGPA | No active backlogs",
                    salary_package="8.5 LPA",
                    deadline=date.today() + timedelta(days=14),
                    apply_link="https://example.com/careers/technova-swe",
                    description="Full-stack Python, PostgreSQL, and cloud microservices role.",
                ),
                Placement(
                    company_id=c2.id,
                    role_title="Junior AI & Data Engineer",
                    department="Artificial Intelligence & Data Science",
                    eligibility="B.Tech AI&DS / CSE | Min 7.5 CGPA",
                    salary_package="10.0 LPA",
                    deadline=date.today() + timedelta(days=18),
                    apply_link="https://example.com/careers/datapulse-ai",
                    description="Work on LLM pipelines, NLP retrieval, and data engineering.",
                ),
            ]
        )
        db.session.add_all(
            [
                Internship(
                    company_id=c1.id,
                    role_title="Backend Flask & DevOps Intern",
                    department="Information Technology",
                    eligibility="Pre-final / Semester 5+ CSE & IT students",
                    stipend="Rs. 25,000 / month",
                    duration="6 Months",
                    deadline=date.today() + timedelta(days=10),
                    apply_link="https://example.com/internships/technova",
                    description="Hands-on mentorship with production APIs and CI/CD pipelines.",
                ),
                Internship(
                    company_id=c2.id,
                    role_title="NLP Research & Data Science Intern",
                    department="Computer Science",
                    eligibility="Semester 5+ students with Python & ML fundamentals",
                    stipend="Rs. 30,000 / month",
                    duration="3 Months",
                    deadline=date.today() + timedelta(days=12),
                    apply_link="https://example.com/internships/datapulse",
                    description="Build evaluation datasets and lightweight NLP classifiers.",
                ),
            ]
        )
        counts["placements"] += 4

    # Seed Assignments
    if Assignment.query.count() == 0:
        teacher_user = User.query.filter_by(role="teacher").first() or admin_user
        now_utc = datetime.now(timezone.utc)
        db.session.add_all(
            [
                Assignment(
                    title="ER Diagram & 3NF Relational Schema Design",
                    description="Design a normalized 3NF PostgreSQL schema for a Smart Campus system with at least 6 tables, foreign keys, and sample SQL queries.",
                    department="Computer Science",
                    semester=5,
                    subject="Database Management Systems (CS501)",
                    due_date=now_utc + timedelta(days=6),
                    max_marks=50,
                    created_by=teacher_user.id,
                ),
                Assignment(
                    title="A* Pathfinding & Minimax Implementation in Python",
                    description="Implement A* search on a weighted grid and analyze heuristic admissibility in a short PDF report.",
                    department="Computer Science",
                    semester=5,
                    subject="Artificial Intelligence (CS502)",
                    due_date=now_utc + timedelta(days=11),
                    max_marks=100,
                    created_by=teacher_user.id,
                ),
            ]
        )
        counts["assignments"] += 2

    # Seed Digital Library Books
    if Book.query.count() == 0:
        sample_books = [
            ("Database System Concepts", "Abraham Silberschatz", "DBMS", "978-0078022159", "Computer Science", "Comprehensive textbook covering ER modeling, SQL, normalization, and transactions.", 10, 7),
            ("Operating System Concepts", "Silberschatz & Galvin", "Operating System", "978-1119456339", "Computer Science", "Standard reference for processes, scheduling, synchronization, deadlocks, and virtual memory.", 8, 5),
            ("Computer Networking: A Top-Down Approach", "James F. Kurose & Keith W. Ross", "Computer Networks", "978-0133594140", "Information Technology", "Application-to-physical layer networking concepts with protocol walkthroughs.", 9, 6),
            ("Introduction to Algorithms (CLRS)", "Thomas H. Cormen", "Data Structures", "978-0262046305", "Computer Science", "Authoritative guide on sorting, trees, graphs, dynamic programming, and complexity.", 6, 2),
            ("Artificial Intelligence: A Modern Approach", "Stuart Russell & Peter Norvig", "Artificial Intelligence", "978-0134610993", "Artificial Intelligence & Data Science", "Search, adversarial games, logic, probabilistic reasoning, and machine learning.", 7, 4),
            ("Fluent Python", "Luciano Ramalho", "Python", "978-1492056355", "Computer Science", "Deep dive into Pythonic data structures, decorators, generators, and concurrency.", 5, 0),
        ]
        for title, author, subj, isbn, dept, desc, total_cp, avail_cp in sample_books:
            db.session.add(
                Book(
                    title=title,
                    author=author,
                    subject=subj,
                    isbn=isbn,
                    department=dept,
                    description=desc,
                    total_copies=total_cp,
                    available_copies=avail_cp,
                )
            )
            counts["books"] += 1

    # Seed Campus Navigation Locations
    if CampusLocation.query.count() == 0:
        sample_locations = [
            ("Department of Computer Science", "Department", "Academic Block A", "3rd Floor", "Houses CS classrooms (CS-301 to CS-305), faculty cabins, and HOD office.", "9:00 AM - 5:00 PM"),
            ("AI & NLP Research Laboratory", "Laboratory", "Academic Block A", "2nd Floor (Room AI-Lab)", "Equipped with high-performance workstations for AI, ML, and Python practicals.", "8:30 AM - 6:00 PM"),
            ("Central Library & Digital Hub", "Library", "Knowledge Center Building", "1st & 2nd Floor", "Over 25,000 books, quiet reading hall, and 24/7 digital e-library terminals.", "8:30 AM - 8:00 PM"),
            ("Administrative & Accounts Office", "Administrative Office", "Admin Block", "Ground Floor (Rooms 101-105)", "Handles admissions, fee receipts, scholarships, bonafide certificates, and ID cards.", "9:00 AM - 5:00 PM"),
            ("Examination Cell", "Examination Department", "Academic Block A", "Ground Floor (Room A-104)", "Issues exam hall tickets, revaluation forms, and semester marksheets.", "10:00 AM - 4:00 PM"),
            ("Main Campus Canteen & Food Court", "Canteen", "Student Activity Center", "Ground Floor", "Hygienic meals, snacks, tea/coffee counter, and outdoor student seating.", "7:30 AM - 8:30 PM"),
            ("Innovation Hub & Auditorium", "Classroom", "Central Auditorium Wing", "1st Floor", "Used for minor project mentoring, hackathons, guest lectures, and seminars.", "9:00 AM - 7:00 PM"),
        ]
        for name, cat, bldg, floor, desc, timings in sample_locations:
            db.session.add(
                CampusLocation(
                    name=name,
                    category=cat,
                    building=bldg,
                    floor=floor,
                    description=desc,
                    timings=timings,
                )
            )
            counts["locations"] += 1

    # Seed initial Support Ticket, Feedback & Notification for demo student
    if primary_student and SupportTicket.query.count() == 0:
        ticket = SupportTicket(
            user_id=primary_student.id,
            subject="Wi-Fi Login Reset Request",
            category="IT & Wi-Fi",
            description="Unable to connect laptop to SmartCampus-Secure after changing portal password.",
            status="In Progress",
        )
        db.session.add(ticket)
        db.session.flush()
        db.session.add(
            TicketResponse(
                ticket_id=ticket.id,
                responder_id=admin_user.id,
                message="IT Helpdesk has refreshed your RADIUS credentials. Please reconnect using your roll number.",
            )
        )

    if primary_student and Feedback.query.count() == 0:
        db.session.add(
            Feedback(
                user_id=primary_student.id,
                category="Academics",
                rating=5,
                comments="The new Smart Campus portal makes checking timetables and AI study notes super convenient!",
                is_anonymous=False,
                status="Reviewed",
            )
        )

    if primary_student and Notification.query.count() == 0:
        db.session.add_all(
            [
                Notification(
                    user_id=primary_student.id,
                    title="Welcome to Smart Campus Assistant",
                    message="Explore your attendance tracker, AI Study Assistant, assignments, placements, and digital library.",
                    category="General",
                    link="/student/dashboard",
                ),
                Notification(
                    user_id=primary_student.id,
                    title="Attendance Alert: Operating Systems (CS503)",
                    message="Your attendance in Operating Systems is currently 70.0% (below 75%).",
                    category="Attendance",
                    link="/student/attendance",
                ),
            ]
        )

    db.session.commit()
    return counts


def _register_health_route(app: Flask) -> None:
    """Register lightweight health check route for Vercel and monitoring."""

    @app.route("/health")
    def health_check():
        if not app.config.get("DB_CONFIGURED"):
            return (
                jsonify(
                    {
                        "status": "degraded",
                        "database": "unconfigured",
                        "message": "DATABASE_URL environment variable is not set.",
                    }
                ),
                503,
            )
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok", "database": "connected"}), 200
        except SQLAlchemyError as exc:
            db.session.rollback()
            app.logger.error("Health check database error: %s", exc)
            return jsonify({"status": "error", "database": "unreachable"}), 503


def _register_error_handlers(app: Flask) -> None:
    """Register clean HTTP and database error handlers."""

    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Access forbidden."}), 403
        return (
            render_template(
                "errors/500.html",
                error_code=403,
                error_title="Access Denied (403)",
                error_message="You do not have permission to view this page.",
            ),
            403,
        )

    @app.errorhandler(OperationalError)
    def database_connection_error(error):
        db.session.rollback()
        app.logger.error("PostgreSQL connection error: %s", error)
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": "Database connection unavailable. Please verify DATABASE_URL."
                    }
                ),
                503,
            )
        return (
            render_template(
                "errors/500.html",
                error_code=503,
                error_title="Database Connection Error",
                error_message=(
                    "Unable to connect to the PostgreSQL database. "
                    "Please check that DATABASE_URL is configured and the database server is reachable."
                ),
            ),
            503,
        )

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.error("Internal server error: %s", error)
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected server error occurred."}), 500
        return (
            render_template(
                "errors/500.html",
                error_code=500,
                error_title="Internal Server Error (500)",
                error_message="Something went wrong on our end. Please try again in a moment.",
            ),
            500,
        )


def _register_cli_commands(app: Flask) -> None:
    """Register explicit database initialization, admin creation, and seeding commands."""

    @app.cli.command("init-db")
    def init_db_command():
        """Create all PostgreSQL tables defined in SQLAlchemy models."""
        if not app.config.get("DB_CONFIGURED"):
            raise click.ClickException(
                "DATABASE_URL is not set. Configure .env or environment variables before running init-db."
            )
        db.create_all()
        click.echo("Successfully initialized all PostgreSQL tables.")

    @app.cli.command("create-admin")
    @click.option("--name", default=lambda: os.environ.get("ADMIN_NAME", "Campus Administrator"))
    @click.option("--email", default=lambda: os.environ.get("ADMIN_EMAIL", "admin@campus.edu"))
    @click.option("--password", default=lambda: os.environ.get("ADMIN_PASSWORD", "Admin@12345"))
    def create_admin_command(name: str, email: str, password: str):
        """Create or verify the administrator user account."""
        from app.models import User

        if not app.config.get("DB_CONFIGURED"):
            raise click.ClickException("DATABASE_URL is not configured.")

        existing = User.query.filter_by(email=email.lower()).first()
        if existing:
            click.echo(f"Administrator account already exists: {existing.email}")
            return

        admin = User(
            name=name,
            email=email.lower(),
            roll_number=None,
            department="Administration",
            semester=None,
            role="admin",
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Created administrator account: {admin.email}")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Initialize tables (if needed) and populate sample multi-department campus data."""
        if not app.config.get("DB_CONFIGURED"):
            raise click.ClickException("DATABASE_URL is not configured.")

        db.create_all()
        counts = seed_campus_data()
        click.echo(
            "Database seeded successfully: "
            f"{counts['users']} users, {counts['timetables']} timetable slots, "
            f"{counts['exams']} exams, {counts['notices']} notices, "
            f"{counts['events']} events, {counts['faqs']} FAQs."
        )
