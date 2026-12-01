# AI-Based Smart Campus Assistant

A complete, production-ready, Vercel-compatible college minor project built with **Python Flask**, **PostgreSQL (Neon)**, **SQLAlchemy ORM**, **Bootstrap 5**, and **Python NLP**.

---

## 1. Project Introduction

The **AI-Based Smart Campus Assistant** centralizes academic schedules, examination timetables, official notices, campus events, and an intelligent AI chatbot into a single responsive web platform. Designed from the ground up for **serverless deployment on Vercel** with **Neon PostgreSQL**, it eliminates reliance on local SQLite files, background daemons, or heavy ML packages.

---

## 2. Project Objectives

- Provide students with one-click access to timetables, exam schedules, notices, and campus events.
- Improve communication between college administration and students.
- Offer an AI-powered chatbot grounded strictly in real PostgreSQL records (zero hallucinated campus details).
- Deliver role-based dashboards for **Students** and **Administrators**.
- Run seamlessly both locally on Windows (VS Code) and live on **Vercel**.

---

## 3. Features

### Student Portal
- **Student Dashboard**: Displays student name, roll number, department, semester, today's classes, upcoming exams, recent notices, and upcoming events.
- **Class Timetable**: Filter schedules by day, department, and semester.
- **Examination Schedule**: View exam dates, timings, subjects, and rooms.
- **College Notices**: Search circulars and filter by category.
- **Campus Events**: Browse upcoming and past workshops, fests, and seminars.
- **AI Campus Chatbot**: Built-in Python NLP (text preprocessing, intent recognition, entity extraction, and hybrid similarity matching) backed by PostgreSQL, with optional `GEMINI_API_KEY` enhancement and persisted chat history.
- **Student Profile**: Update academic details and change password securely.

### Extended Smart Campus Modules
- **Smart Attendance Tracker**: Subject-wise attendance, dynamic percentage, progress bars, and low-attendance (< 75%) warnings.
- **AI Study Assistant**: Concept explanations, short revision notes, simple explanations, code examples, and exam prep across Python, DBMS, OS, Computer Networks, Software Engineering, Data Structures, and AI.
- **Campus Lost & Found**: Report lost/found items with optional Cloudinary cloud image upload (gracefully works without images if cloud storage isn't configured), search, and admin recovery moderation.
- **Placement & Internship Portal**: Partner companies, full-time placements, internships, salary/stipend, eligibility filters, and application links.
- **AI Notice Summarizer**: Extractive or Gemini-powered notice summaries extracting key dates and eligibility without inventing facts.
- **Student Feedback System**: Category ratings, comments, optional anonymous submission, and admin review status.
- **Assignment Management**: Teacher/Admin assignment creation, cloud/link student submissions, and marks/feedback grading.
- **Digital Library**: Searchable catalog by title, author, and subject with live copy availability and library announcements.
- **Student Help Desk**: Ticket submission (`Open`, `In Progress`, `Resolved`), admin responses, and automatic student notifications.
- **Smart Global Search**: Grouped PostgreSQL search across Notices, Events, Timetable, Exams, Library Books, Placements, and Internships.
- **In-App Notification System**: Database-backed unread notification counts and mark-as-read controls (no background daemon required).
- **Campus Navigation**: Directory of departments, classrooms, labs, library, offices, and canteen with optional map image.

### Teacher / Faculty Portal
- **Separate Teacher Login** (`/teacher/login` or Teacher tab on `/login`): Role-verified faculty login.
- **CSV Timetable Upload**: Bulk upload timetables in-memory via `.csv` with live browser preview and downloadable sample CSV template (`teacher.manage_timetable`), plus individual slot add/edit/delete.
- **Post Notifications**: Publish, edit, and delete official college notices (`teacher.manage_notices`).
- **Schedule Examinations**: Create, edit, and manage examination dates, timings, and room allocations (`teacher.manage_exams`).

### Admin Portal
- **Admin Dashboard**: Live counts for students, teachers, notices, events, timetable entries, exam schedules, and chatbot FAQs, plus 1-click **Load Sample Campus Data**.
- **Full CRUD Management**: Register and manage Students, Teachers, and Admins, plus Notices, Events, Timetable Slots, Examination Schedules, and Chatbot FAQs.
- **Admin Registration**: Supports first-admin bootstrap (when no admin exists yet) and code-protected Admin/Teacher self-registration via `ADMIN_REGISTRATION_CODE` and `TEACHER_REGISTRATION_CODE`.
- **Role-Based Access Control (RBAC)**: Protected routes prevent students from accessing `/teacher/*` or `/admin/*`, and prevent teachers from accessing `/admin/*`.

---

## 4. Technology Stack

- **Frontend**: HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3, Bootstrap Icons, Jinja2
- **Backend**: Python 3.12, Flask 3.1, Flask-Login, Flask-WTF (CSRF), Flask-Migrate
- **Database**: PostgreSQL (Neon PostgreSQL for production), SQLAlchemy 2.0 ORM, `psycopg2-binary`
- **AI / NLP**: Custom lightweight Python NLP (`nlp_service.py`) + optional Google Gemini REST API (`GEMINI_API_KEY`)
- **Deployment**: Vercel (zero-config Flask detection) & GitHub

---

## 5. Folder Structure

```text
AI-Based-Smart-Campus-Assistant/
├── app.py                        # Root Vercel/Flask entry point exposing `app`
├── config.py                     # Serverless & local PostgreSQL configuration
├── requirements.txt              # Lightweight Vercel-compatible dependencies
├── README.md
├── .env.example
├── .gitignore
├── .python-version               # Python 3.12 for Vercel
├── app/
│   ├── __init__.py               # Application factory, error handlers, CLI commands
│   ├── extensions.py             # SQLAlchemy, Migrate, LoginManager, CSRFProtect
│   ├── models.py                 # PostgreSQL SQLAlchemy models
│   ├── routes/
│   │   ├── __init__.py           # Blueprint registration & @admin_required
│   │   ├── auth.py               # Home, Login, Register, Logout
│   │   ├── student.py            # Student Dashboard & Profile
│   │   ├── admin.py              # Admin Dashboard & CRUD routes
│   │   ├── chatbot.py            # Chatbot UI & JSON API routes
│   │   ├── timetable.py          # Timetable viewer
│   │   ├── notices.py            # Notice search & filtering
│   │   ├── events.py             # Campus events viewer
│   │   └── exams.py              # Examination schedule viewer
│   ├── services/
│   │   ├── __init__.py
│   │   ├── nlp_service.py        # Preprocessing, tokenization, intent & similarity
│   │   └── chatbot_service.py    # PostgreSQL retrieval & optional Gemini phrasing
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── student/              # 7 student portal templates
│   │   ├── admin/                # 6 admin management templates
│   │   └── errors/               # 404.html & 500.html
│   └── static/
│       ├── css/                  # style.css, dashboard.css, chatbot.css, admin.css
│       ├── js/                   # main.js, dashboard.js, chatbot.js
│       └── images/
│           └── logo.png
└── tests/
    ├── test_auth.py
    ├── test_chatbot.py
    └── test_routes.py
```

---

## 6. Database Schema

1. **`users` (`User`)**: `id`, `name`, `email`, `password_hash`, `roll_number`, `department`, `semester`, `role`, `created_at`
2. **`notices` (`Notice`)**: `id`, `title`, `description`, `category`, `created_at`, `created_by` (FK -> `users.id`)
3. **`timetables` (`Timetable`)**: `id`, `department`, `semester`, `day`, `subject`, `start_time`, `end_time`, `room`
4. **`exam_schedules` (`ExamSchedule`)**: `id`, `subject`, `exam_date`, `exam_time`, `department`, `semester`, `room`
5. **`campus_events` (`CampusEvent`)**: `id`, `title`, `description`, `event_date`, `venue`, `organizer`
6. **`chat_history` (`ChatHistory`)**: `id`, `user_id` (FK -> `users.id`), `question`, `answer`, `created_at`
7. **`faqs` (`FAQ`)**: `id`, `question`, `answer`, `category`, `keywords`, `created_at`

---

## 7. Local Installation (Windows / VS Code)

1. Open the project folder in **VS Code**.
2. Ensure **Python 3.12** is installed (`python --version`).
3. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```

---

## 8. Virtual Environment Setup (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

> If PowerShell blocks script execution, run:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

---

## 9. Database Configuration (Local PostgreSQL or Neon PostgreSQL)

### Option A: Neon PostgreSQL (Recommended for both Local & Vercel)
1. Create a free database at [neon.tech](https://neon.tech).
2. Copy the **Pooled Connection String** (recommended for Vercel serverless).
3. Set `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=postgresql://username:password@ep-xxxxx-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```

### Option B: Local PostgreSQL
Create a database named `smart_campus` in pgAdmin or `psql`, then set `.env`:
```env
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/smart_campus
```

### Initialize Tables & Seed Sample Data
Tables are **not** auto-created on every HTTP request. Initialize them once using the Flask CLI:

```powershell
$env:FLASK_APP = "app.py"
flask init-db
flask seed-db
```

Or using **Flask-Migrate**:
```powershell
flask db init
flask db migrate -m "Initial PostgreSQL schema"
flask db upgrade
```

---

## 10. How to Run the Project Locally

```powershell
python app.py
```

Open your browser at `http://127.0.0.1:5000`.

### Running Automated Tests
```powershell
pytest -v
```

### Seeded Demo Credentials (after `flask seed-db`)
- **Admin**: `admin@campus.edu` / `Admin@12345`
- **Teacher**: `teacher@campus.edu` / `Teacher@123`
- **Student (CSE Sem 5)**: `student@campus.edu` / `Student@123`
- **Student (IT Sem 5)**: `it.student@campus.edu` / `Student@123`
- **Student (AI&DS Sem 5)**: `ai.student@campus.edu` / `Student@123`

---

## 11. GitHub Upload Instructions

```powershell
git init
git add .
git commit -m "Initial commit: AI-Based Smart Campus Assistant"
git branch -M main
git remote add origin https://github.com/<your-username>/AI-Based-Smart-Campus-Assistant.git
git push -u origin main
```

> Never commit your `.env` file. `.gitignore` already excludes `.env` and `.venv/`.

---

## 12. Vercel Deployment Instructions

This repository uses Vercel's **automatic Flask framework detection** (`app.py` at root exposing `app`, plus `requirements.txt` and `.python-version`). No custom `vercel.json` is needed.

1. Log in to [vercel.com](https://vercel.com) and click **Add New... -> Project**.
2. Import your GitHub repository.
3. Leave **Framework Preset** as detected (or `Other` / `Flask`) and **Root Directory** as `./`.
4. Add the required **Environment Variables** (see Section 13).
5. Click **Deploy**.
6. Once deployed, verify `/health` returns `{"database": "connected", "status": "ok"}`.

---

## 13. Environment Variable Configuration (Vercel)

Add these under **Vercel Project Settings -> Environment Variables**:

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | **Yes** | Neon PostgreSQL pooled connection string (`postgresql://...?sslmode=require`) |
| `SECRET_KEY` | **Yes** | Strong random 32+ character string for Flask session signing & CSRF |
| `FLASK_ENV` | Recommended | Set to `production` |
| `GEMINI_API_KEY` | Optional | Google Gemini API key for natural-language polishing of DB answers |
| `ADMIN_REGISTRATION_CODE` | Optional | Authorization code required to self-register as Admin once an admin exists |
| `TEACHER_REGISTRATION_CODE` | Optional | Authorization code required to self-register as Teacher |

---

## 14. Admin Account Creation

You can create or verify an administrator account against your production Neon database from your local terminal (with `.env` pointing to your Neon `DATABASE_URL`):

```powershell
$env:FLASK_APP = "app.py"
flask init-db
flask create-admin --name "College Admin" --email "admin@campus.edu" --password "YourStrongPassword123"
```

---

## 15. Common Deployment Errors and Solutions

1. **`No such table` / `UndefinedTable` on Vercel**
   - **Cause**: Database tables were not initialized in Neon PostgreSQL.
   - **Fix**: Point your local `.env` `DATABASE_URL` to your Neon connection string and run `flask init-db` (and optionally `flask seed-db`) once.
2. **`Can't load plugin: sqlalchemy.dialects:postgres`**
   - **Cause**: Connection string starts with `postgres://` instead of `postgresql://`.
   - **Fix**: `config.py` automatically normalizes `postgres://` to `postgresql://`.
3. **SSL / Idle Connection Dropped on Neon**
   - **Cause**: Serverless cold starts reuse stale pooled connections.
   - **Fix**: `config.py` automatically enables `NullPool` and `pool_pre_ping=True` when `VERCEL` is detected, and Neon URLs include `?sslmode=require`.
4. **CSRF Token Error (`400 Bad Request`) on Login**
   - **Cause**: `SECRET_KEY` is missing or changes between serverless invocations.
   - **Fix**: Set a fixed, long `SECRET_KEY` in Vercel Environment Variables and redeploy.
5. **500 Error on `psycopg2` Build**
   - **Cause**: Using `psycopg2` source package instead of `psycopg2-binary`.
   - **Fix**: Keep `psycopg2-binary==2.9.10` in `requirements.txt` alongside `.python-version` set to `3.12`.
