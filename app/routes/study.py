from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from app.services.study_service import SUPPORTED_SUBJECTS, generate_study_response

study_bp = Blueprint("study", __name__)


@study_bp.route("/study-assistant")
@study_bp.route("/student/study-assistant")
@login_required
def study_assistant_page():
    """Render the dedicated AI Study Assistant workspace."""
    sample_prompts = [
        {"subject": "Python", "mode": "notes", "question": "Summarize Python list, tuple, set, and dictionary differences"},
        {"subject": "DBMS", "mode": "explain", "question": "Explain 1NF, 2NF, 3NF, and BCNF normalization with examples"},
        {"subject": "Operating System", "mode": "exam_prep", "question": "Key deadlock conditions and CPU scheduling formulas for exam"},
        {"subject": "Computer Networks", "mode": "simple", "question": "Explain OSI 7 layers and TCP 3-way handshake simply"},
        {"subject": "Data Structures", "mode": "code", "question": "Write binary search in Python and explain time complexity"},
        {"subject": "Artificial Intelligence", "mode": "explain", "question": "How does A* search algorithm work with heuristics?"},
    ]
    return render_template(
        "student/study_assistant.html",
        subjects=SUPPORTED_SUBJECTS,
        sample_prompts=sample_prompts,
    )


@study_bp.route("/api/study/ask", methods=["POST"])
@login_required
def ask_study_assistant():
    """Answer academic questions using Gemini API if configured or rule-based KB."""
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "Python").strip()
    question = (data.get("question") or "").strip()
    mode = (data.get("mode") or "explain").strip()

    if not question:
        return jsonify({"error": "Please enter a study question or topic."}), 400
    if len(question) > 600:
        return jsonify({"error": "Question must be 600 characters or fewer."}), 400

    reply = generate_study_response(subject=subject, question=question, mode=mode)
    return jsonify(reply)
