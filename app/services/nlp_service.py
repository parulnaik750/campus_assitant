import re
from datetime import datetime, timedelta
from difflib import SequenceMatcher

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "do", "does", "did", "can", "could", "will", "would", "shall", "should",
    "may", "might", "must", "have", "has", "had", "i", "me", "my", "we",
    "our", "you", "your", "he", "she", "it", "they", "them", "this", "that",
    "these", "those", "in", "on", "at", "to", "for", "of", "with", "from",
    "by", "about", "as", "into", "like", "through", "after", "before",
    "between", "out", "against", "during", "without", "under", "around",
    "please", "tell", "show", "give", "find", "get", "know", "want", "need",
    "there", "any", "all", "some", "and", "or", "but", "if", "so",
}

SYNONYM_MAP = {
    "tt": "timetable",
    "schedule": "timetable",
    "schedules": "timetable",
    "routine": "timetable",
    "classes": "class",
    "lectures": "class",
    "lecture": "class",
    "period": "class",
    "periods": "class",
    "lab": "class",
    "labs": "class",
    "exams": "exam",
    "examination": "exam",
    "examinations": "exam",
    "test": "exam",
    "tests": "exam",
    "midterm": "exam",
    "midsem": "exam",
    "endsem": "exam",
    "finals": "exam",
    "datesheet": "exam",
    "notices": "notice",
    "circular": "notice",
    "circulars": "notice",
    "announcement": "notice",
    "announcements": "notice",
    "memo": "notice",
    "updates": "notice",
    "events": "event",
    "fest": "event",
    "fests": "event",
    "workshop": "event",
    "workshops": "event",
    "seminar": "event",
    "seminars": "event",
    "hackathon": "event",
    "activities": "event",
    "timings": "timing",
    "hours": "timing",
    "open": "timing",
    "close": "timing",
    "departments": "department",
    "dept": "department",
    "branch": "department",
    "branches": "department",
    "faqs": "faq",
    "dbms": "database management systems",
    "os": "operating systems",
    "cn": "computer networks",
    "ai": "artificial intelligence",
    "se": "software engineering",
    "ml": "machine learning",
}

DAY_ALIASES = {
    "monday": "Monday",
    "mon": "Monday",
    "tuesday": "Tuesday",
    "tue": "Tuesday",
    "tues": "Tuesday",
    "wednesday": "Wednesday",
    "wed": "Wednesday",
    "thursday": "Thursday",
    "thu": "Thursday",
    "thur": "Thursday",
    "thurs": "Thursday",
    "friday": "Friday",
    "fri": "Friday",
    "saturday": "Saturday",
    "sat": "Saturday",
    "sunday": "Sunday",
    "sun": "Sunday",
}

DEPARTMENT_ALIASES = {
    "artificial intelligence and data science": "Artificial Intelligence & Data Science",
    "artificial intelligence": "Artificial Intelligence & Data Science",
    "data science": "Artificial Intelligence & Data Science",
    "aids": "Artificial Intelligence & Data Science",
    "computer science": "Computer Science",
    "cse": "Computer Science",
    "cs": "Computer Science",
    "information technology": "Information Technology",
    "it": "Information Technology",
    "electronics and communication": "Electronics & Communication",
    "electronics": "Electronics & Communication",
    "ece": "Electronics & Communication",
    "mechanical engineering": "Mechanical Engineering",
    "mechanical": "Mechanical Engineering",
    "mech": "Mechanical Engineering",
    "civil engineering": "Civil Engineering",
    "civil": "Civil Engineering",
    "electrical engineering": "Electrical Engineering",
    "electrical": "Electrical Engineering",
    "eee": "Electrical Engineering",
}

ORDINAL_SEMESTERS = {
    "first": 1, "1st": 1,
    "second": 2, "2nd": 2,
    "third": 3, "3rd": 3,
    "fourth": 4, "4th": 4,
    "fifth": 5, "5th": 5,
    "sixth": 6, "6th": 6,
    "seventh": 7, "7th": 7,
    "eighth": 8, "8th": 8,
}

INTENT_KEYWORDS = {
    "greeting": {"hi", "hello", "hey", "greetings", "morning", "afternoon", "evening"},
    "help": {"help", "assist", "support", "guide", "capabilities", "menu"},
    "profile": {"profile", "roll", "semester", "account", "details"},
    "timetable": {
        "timetable", "class", "subject", "subjects", "room", "classroom",
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
        "today", "tomorrow", "slot", "professor", "faculty", "next",
    },
    "exam": {
        "exam", "hall", "paper", "semester", "marksheet", "result", "date", "dates",
    },
    "notice": {
        "notice", "notification", "news", "latest", "holiday", "scholarship",
        "important", "admit", "form", "deadline", "placement",
    },
    "event": {
        "event", "venue", "organizer", "cultural", "technical", "symposium",
        "competition", "expo", "ctf", "cybersecurity",
    },
    "faq": {
        "office", "timing", "library", "hostel", "canteen", "wifi", "fee", "fees",
        "admission", "attendance", "id", "card", "contact", "email", "phone",
        "dean", "principal", "hod", "department", "bus", "transport", "placement",
        "scholarship", "anti", "ragging", "faq", "rule", "rules", "policy",
        "sports", "medical", "cell",
    },
}


def preprocess_text(text: str) -> str:
    """Convert text to lowercase, strip special punctuation, and normalize whitespace."""
    if not text:
        return ""
    lowered = text.lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def tokenize(text: str, remove_stopwords: bool = True) -> list[str]:
    """Tokenize text, expand domain synonyms, and optionally remove stopwords."""
    cleaned = preprocess_text(text)
    if not cleaned:
        return []
    tokens: list[str] = []
    for raw_token in cleaned.split():
        normalized = SYNONYM_MAP.get(raw_token, raw_token)
        for part in normalized.split():
            if remove_stopwords and part in STOPWORDS:
                continue
            tokens.append(part)
    return tokens


def extract_day(text: str) -> str | None:
    """Extract a weekday name from user text, resolving 'today' and 'tomorrow'."""
    cleaned = preprocess_text(text)
    words = cleaned.split()
    now = datetime.now()
    if "today" in words:
        return now.strftime("%A")
    if "tomorrow" in words:
        return (now + timedelta(days=1)).strftime("%A")
    for word in words:
        if word in DAY_ALIASES:
            return DAY_ALIASES[word]
    return None


def extract_semester(text: str) -> int | None:
    """Extract semester number (1-8) from phrases like 'sem 4' or '4th semester'."""
    cleaned = preprocess_text(text)
    match = re.search(r"\b(?:sem|semester)\s*([1-8])\b", cleaned)
    if match:
        return int(match.group(1))
    match_rev = re.search(r"\b([1-8])(?:st|nd|rd|th)?\s*(?:sem|semester)\b", cleaned)
    if match_rev:
        return int(match_rev.group(1))
    for word, sem in ORDINAL_SEMESTERS.items():
        if re.search(rf"\b{word}\s+(?:sem|semester)\b", cleaned):
            return sem
    return None


def extract_department(text: str) -> str | None:
    """Extract department full name from aliases or substrings."""
    cleaned = preprocess_text(text)
    for alias, full_name in sorted(DEPARTMENT_ALIASES.items(), key=lambda item: -len(item[0])):
        if re.search(rf"\b{re.escape(alias)}\b", cleaned):
            return full_name
    return None


def detect_intent(text: str) -> tuple[str, float]:
    """Recognize primary user intent using normalized keyword matching."""
    tokens = tokenize(text, remove_stopwords=True)
    raw_tokens = tokenize(text, remove_stopwords=False)

    if not raw_tokens:
        return ("unknown", 0.0)

    if set(raw_tokens).issubset(INTENT_KEYWORDS["greeting"]) and len(raw_tokens) <= 3:
        return ("greeting", 0.95)

    # Direct check for personal profile questions like "my roll number" or "my student profile"
    cleaned = preprocess_text(text)
    if (
        ("profile" in raw_tokens and ("my" in raw_tokens or "student" in raw_tokens or "show" in raw_tokens))
        or any(phrase in cleaned for phrase in ("my profile", "my roll", "who am i", "my department", "my semester", "student profile"))
    ):
        return ("profile", 0.92)

    scores: dict[str, float] = {}
    token_set = set(tokens) | set(raw_tokens)

    for intent, keywords in INTENT_KEYWORDS.items():
        if intent in {"greeting", "profile"}:
            continue
        matches = token_set & keywords
        if matches:
            score = len(matches) / max(1.0, len(tokens) ** 0.5)
            if intent in token_set:
                score += 0.65
            scores[intent] = score

    if not scores:
        return ("unknown", 0.0)

    best_intent = max(scores, key=scores.get)
    return (best_intent, round(min(1.0, scores[best_intent]), 3))


def compute_similarity(
    query: str,
    candidate_text: str,
    keywords: str | None = None,
) -> float:
    """Compute hybrid token-overlap + sequence similarity score in [0.0, 1.0]."""
    query_tokens = set(tokenize(query))
    candidate_tokens = set(tokenize(candidate_text))

    if not query_tokens or not candidate_tokens:
        return 0.0

    overlap = len(query_tokens & candidate_tokens)
    union = len(query_tokens | candidate_tokens)
    jaccard = overlap / union if union else 0.0
    recall = overlap / len(query_tokens)

    seq_ratio = SequenceMatcher(
        None,
        preprocess_text(query),
        preprocess_text(candidate_text),
    ).ratio()

    keyword_bonus = 0.0
    if keywords:
        kw_tokens = set(tokenize(keywords))
        kw_hits = len(query_tokens & kw_tokens)
        if kw_hits:
            keyword_bonus = min(0.35, 0.15 * kw_hits)

    score = (0.40 * recall) + (0.25 * jaccard) + (0.35 * seq_ratio) + keyword_bonus
    return round(min(1.0, score), 4)
