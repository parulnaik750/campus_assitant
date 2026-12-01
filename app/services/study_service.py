import logging
import re

import requests
from flask import current_app

from app.services.nlp_service import compute_similarity

logger = logging.getLogger(__name__)

SUPPORTED_SUBJECTS = [
    "Python",
    "DBMS",
    "Operating System",
    "Computer Networks",
    "Software Engineering",
    "Data Structures",
    "Artificial Intelligence",
]

STUDY_KNOWLEDGE_BASE = {
    "Python": [
        {
            "keywords": "list tuple dictionary set comprehension mutable immutable",
            "title": "Python Core Data Structures & Comprehensions",
            "explanation": (
                "Python provides four built-in collection types: Lists (ordered, mutable), "
                "Tuples (ordered, immutable), Sets (unordered, unique elements), and Dictionaries "
                "(key-value hash maps). List and dictionary comprehensions offer concise syntax "
                "for transforming sequences."
            ),
            "simple": "Think of a List as an editable shopping list, a Tuple as a sealed receipt, a Set as a bag with no duplicates, and a Dictionary as a contact book mapping names to numbers.",
            "notes": "• List: [] mutable, O(1) append\n• Tuple: () immutable, hashable if items are immutable\n• Set: {} unique elements, O(1) average lookup\n• Dict: {k: v} fast key lookup",
            "code": "squares = [x * x for x in range(1, 6)]\nstudent = {'name': 'Aarav', 'sem': 5}\nprint(squares, student.get('name'))",
            "exam_prep": "Common exam questions compare list vs tuple mutability, shallow vs deep copy, and time complexity of dictionary/set lookups.",
        },
        {
            "keywords": "oop class object inheritance polymorphism encapsulation decorator generator",
            "title": "Object-Oriented Programming, Decorators & Generators",
            "explanation": (
                "Python supports classes, inheritance, polymorphism, and encapsulation. "
                "Decorators wrap functions to extend behavior without modifying source code, "
                "while generators use `yield` for memory-efficient lazy iteration."
            ),
            "simple": "A class is a blueprint (like a car design), an object is an actual car, a decorator is a gift-wrapper around a function, and a generator hands out one item at a time instead of loading everything in RAM.",
            "notes": "• `__init__` initializes instance state\n• `@staticmethod` / `@classmethod` vs instance methods\n• `yield` pauses function state for generators\n• MRO (Method Resolution Order) governs multiple inheritance",
            "code": "def count_up(n):\n    for i in range(1, n + 1):\n        yield i\n\nprint(list(count_up(5)))",
            "exam_prep": "Practice writing a small class with inheritance + `super()`, and explain `yield` vs `return` for viva questions.",
        },
    ],
    "DBMS": [
        {
            "keywords": "normalization 1nf 2nf 3nf bcnf functional dependency anomaly",
            "title": "Database Normalization (1NF, 2NF, 3NF, BCNF)",
            "explanation": (
                "Normalization organizes relational tables to reduce data redundancy and eliminate "
                "insertion, update, and deletion anomalies using functional dependencies."
            ),
            "simple": "Normalization is like organizing messy spreadsheets into separate clean sheets (Students, Courses, Enrollments) so changing one detail doesn't require editing 50 rows.",
            "notes": "• 1NF: Atomic values, no repeating groups\n• 2NF: In 1NF + no partial dependency on composite key\n• 3NF: In 2NF + no transitive dependency (non-key -> non-key)\n• BCNF: Every determinant is a candidate key",
            "code": "CREATE TABLE students (\n  id SERIAL PRIMARY KEY,\n  name VARCHAR(100) NOT NULL,\n  dept_id INT REFERENCES departments(id)\n);",
            "exam_prep": "Always memorize formal definitions of 1NF–BCNF with one concrete functional-dependency example (e.g., A -> B, B -> C).",
        },
        {
            "keywords": "acid transaction concurrency lock join sql index primary foreign key",
            "title": "ACID Properties, Transactions & SQL Joins",
            "explanation": (
                "Database transactions guarantee reliability via ACID properties: Atomicity, "
                "Consistency, Isolation, and Durability. SQL Joins (INNER, LEFT, RIGHT, FULL) "
                "combine related rows across normalized tables via foreign keys."
            ),
            "simple": "ACID in a bank transfer means either both debit and credit succeed together or neither happens (Atomicity), rules stay valid (Consistency), parallel users don't corrupt data (Isolation), and saved data survives crashes (Durability).",
            "notes": "• Atomicity: All-or-nothing (COMMIT / ROLLBACK)\n• Consistency: Integrity constraints preserved\n• Isolation: Concurrent transactions don't interfere\n• Durability: Persisted to non-volatile storage",
            "code": "SELECT s.name, a.subject, a.attended_classes\nFROM users s\nINNER JOIN attendances a ON s.id = a.student_id\nWHERE a.semester = 5;",
            "exam_prep": "Expect 5–10 mark questions on ACID properties, 2-Phase Locking (2PL), and differences between INNER JOIN and LEFT JOIN.",
        },
    ],
    "Operating System": [
        {
            "keywords": "process thread cpu scheduling fcfs sjf round robin priority",
            "title": "Processes, Threads & CPU Scheduling",
            "explanation": (
                "A process is an executing program with isolated memory, whereas threads are "
                "lightweight execution units sharing a process's address space. CPU schedulers "
                "(FCFS, SJF, Priority, Round Robin) decide which ready process gets CPU time."
            ),
            "simple": "A process is a separate restaurant kitchen; threads are multiple chefs working inside the same kitchen sharing ingredients. Round Robin gives every chef a fixed turn on the stove.",
            "notes": "• FCFS: Non-preemptive, suffers from convoy effect\n• SJF: Optimal average wait time, may starve long jobs\n• Round Robin: Preemptive with time quantum `q`, fair response time\n• Context switch saves/restores PCB (Process Control Block)",
            "code": "# Turnaround Time = Completion Time - Arrival Time\n# Waiting Time = Turnaround Time - Burst Time",
            "exam_prep": "Practice Gantt chart numericals for SJF (preemptive & non-preemptive) and Round Robin (q = 2 or 4).",
        },
        {
            "keywords": "deadlock banker paging virtual memory page replacement lru fifo semaphore",
            "title": "Deadlocks & Virtual Memory Paging",
            "explanation": (
                "Deadlock occurs when processes wait indefinitely for resources held by each other "
                "under four Coffman conditions: Mutual Exclusion, Hold & Wait, No Preemption, and Circular Wait. "
                "Virtual memory uses paging and page replacement (FIFO, LRU, Optimal) to run programs larger than RAM."
            ),
            "simple": "Deadlock is two cars facing each other on a one-lane bridge where neither backs up. Virtual memory uses disk space as overflow pages while keeping active pages in RAM.",
            "notes": "• 4 Deadlock Conditions: Mutual Exclusion, Hold & Wait, No Preemption, Circular Wait\n• Banker's Algorithm checks for a Safe State\n• Thrashing: Excessive paging drops CPU utilization\n• Belady's Anomaly can occur in FIFO",
            "code": "# Effective Access Time (EAT) with TLB:\n# EAT = hit_ratio * (TLB + Mem) + (1 - hit_ratio) * (TLB + 2 * Mem)",
            "exam_prep": "Practice Banker's Algorithm safety-sequence tables and LRU vs FIFO page-fault count numericals.",
        },
    ],
    "Computer Networks": [
        {
            "keywords": "osi tcp ip layers protocol http dns arp router switch",
            "title": "OSI 7-Layer & TCP/IP Models",
            "explanation": (
                "The OSI model standardizes network communication into 7 layers: Physical, Data Link, "
                "Network, Transport, Session, Presentation, and Application. TCP/IP condenses these into 4 practical layers."
            ),
            "simple": "Sending a web request is like mailing a parcel: Application writes the letter, Transport puts tracking & numbering on it (TCP), Network writes the city/IP address, and Physical puts it on the truck/cable.",
            "notes": "• Layer 2 (Data Link): MAC addresses, Switches, Frames\n• Layer 3 (Network): IP addresses, Routers, Packets\n• Layer 4 (Transport): TCP (reliable) & UDP (fast), Ports\n• Layer 7 (Application): HTTP/HTTPS, DNS, SMTP",
            "code": "# Key Ports: HTTP=80, HTTPS=443, DNS=53, SSH=22, SMTP=25, PostgreSQL=5432",
            "exam_prep": "Know the PDU names (Bits, Frames, Packets, Segments) and protocols at each OSI layer.",
        },
        {
            "keywords": "tcp udp handshake congestion subnetting ip cidr routing",
            "title": "TCP vs UDP, 3-Way Handshake & Subnetting",
            "explanation": (
                "TCP is connection-oriented and reliable using a 3-way handshake (SYN, SYN-ACK, ACK), "
                "flow control, and congestion control. UDP is connectionless and low-latency for video/DNS."
            ),
            "simple": "TCP is a phone call where both sides say 'Hello, can you hear me? Yes!' before talking. UDP is sending postcards quickly without waiting for confirmation.",
            "notes": "• TCP 3-Way Handshake: SYN -> SYN-ACK -> ACK\n• Subnetting: `/24` = 255.255.255.0 (254 usable hosts)\n• Routing: Distance Vector (RIP) vs Link State (OSPF)",
            "code": "# Usable hosts in subnet = 2^(32 - prefix) - 2\n# Example: /26 -> 2^6 - 2 = 62 usable hosts",
            "exam_prep": "Revise TCP vs UDP comparison table, 3-way handshake diagram, and `/24`–`/28` subnetting numericals.",
        },
    ],
    "Software Engineering": [
        {
            "keywords": "sdlc agile scrum waterfall spiral testing black white box unit",
            "title": "SDLC Models (Agile, Waterfall) & Software Testing",
            "explanation": (
                "Software Development Life Cycle (SDLC) models structure requirement analysis, design, "
                "implementation, testing, and maintenance. Waterfall is sequential, whereas Agile/Scrum "
                "delivers working increments in short sprints. Testing includes Unit, Integration, System, Black-box, and White-box testing."
            ),
            "simple": "Waterfall builds the whole house from a fixed blueprint before showing the owner; Agile builds one usable room every 2 weeks and adapts based on feedback.",
            "notes": "• Agile Scrum roles: Product Owner, Scrum Master, Dev Team\n• Black-box testing checks inputs/outputs without viewing code\n• White-box testing checks code paths, branches, and loops\n• SRS = Software Requirements Specification",
            "code": "# Testing Pyramid:\n# 1. Unit Tests (fast, isolated)\n# 2. Integration Tests (DB + Routes)\n# 3. End-to-End / System Tests",
            "exam_prep": "Compare Waterfall vs Agile vs Spiral models and explain Verification vs Validation.",
        },
    ],
    "Data Structures": [
        {
            "keywords": "stack queue linked list array binary tree bst bfs dfs graph sorting merge quick",
            "title": "Core Data Structures, Trees, Graphs & Sorting",
            "explanation": (
                "Data structures organize data for efficient access and modification. Linear structures "
                "include Arrays, Linked Lists, Stacks (LIFO), and Queues (FIFO). Non-linear structures "
                "include Binary Search Trees (BST), Heaps, and Graphs (traversed via BFS and DFS)."
            ),
            "simple": "A Stack is a pile of plates (Last In, First Out), a Queue is a ticket line (First In, First Out), BFS explores level by level like ripples in water, and DFS explores one path as deep as possible first.",
            "notes": "• Stack: LIFO (push/pop O(1))\n• Queue: FIFO (enqueue/dequeue O(1))\n• BST average search: O(log n), worst O(n)\n• Merge Sort: O(n log n) always, stable; Quick Sort: O(n log n) avg, O(n^2) worst",
            "code": "def binary_search(arr, target):\n    lo, hi = 0, len(arr) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if arr[mid] == target:\n            return mid\n        if arr[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1",
            "exam_prep": "Memorize time/space complexities of Merge Sort, Quick Sort, Binary Search, BFS, and DFS, plus Inorder/Preorder/Postorder traversals.",
        },
    ],
    "Artificial Intelligence": [
        {
            "keywords": "search a star heuristic minimax alpha beta nlp machine learning neural supervised",
            "title": "AI Search Algorithms, Game Playing & Machine Learning",
            "explanation": (
                "Artificial Intelligence covers informed/uninformed search (BFS, DFS, A* using f(n)=g(n)+h(n)), "
                "adversarial search (Minimax with Alpha-Beta pruning), Knowledge Representation, NLP, "
                "and Machine Learning (Supervised, Unsupervised, Reinforcement Learning)."
            ),
            "simple": "A* search is like Google Maps combining distance already driven g(n) plus straight-line estimated distance to destination h(n). Supervised learning learns from labeled flashcards; unsupervised finds hidden groups on its own.",
            "notes": "• A*: f(n) = g(n) + h(n), optimal if h(n) is admissible\n• Minimax + Alpha-Beta pruning speeds up two-player game trees\n• Supervised ML: Classification & Regression\n• Unsupervised ML: Clustering (K-Means) & Dimensionality Reduction",
            "code": "# A* evaluation function:\n# f(n) = cost_so_far(n) + heuristic_to_goal(n)",
            "exam_prep": "Practice tracing an A* graph step-by-step, comparing BFS vs DFS vs A*, and contrasting Supervised vs Unsupervised learning.",
        },
    ],
}


def _call_gemini(prompt: str, max_tokens: int = 600) -> str | None:
    """Call Gemini REST API when GEMINI_API_KEY is configured; return None on fallback."""
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": max_tokens},
    }
    try:
        resp = requests.post(endpoint, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                return text
    except Exception as exc:
        logger.warning("Gemini API call skipped/failed: %s", exc)
    return None


def generate_study_response(
    subject: str,
    question: str,
    mode: str = "explain",
) -> dict:
    """Generate structured study help using Gemini API if available or rule-based KB."""
    clean_subject = subject if subject in SUPPORTED_SUBJECTS else "Python"
    clean_question = (question or "").strip()
    clean_mode = (mode or "explain").strip().lower()

    if not clean_question:
        return {
            "subject": clean_subject,
            "mode": clean_mode,
            "answer": "Please enter a topic or academic question to study.",
            "used_ai": False,
        }

    mode_labels = {
        "explain": "Detailed Concept Explanation",
        "notes": "Concise Revision Short Notes",
        "simple": "Simple Beginner-Friendly Explanation",
        "code": "Programming / Technical Example",
        "exam_prep": "Exam Preparation Tips & Key Questions",
    }
    mode_label = mode_labels.get(clean_mode, "Concept Explanation")

    gemini_prompt = (
        f"You are an expert college tutor for {clean_subject}.\n"
        f"Requested format: {mode_label}.\n"
        f"Student Question: {clean_question}\n\n"
        "Provide a clear, accurate, well-structured educational response suitable for "
        "college semester exam preparation. Include short bullet points and a brief code/formula "
        "example when relevant."
    )
    ai_reply = _call_gemini(gemini_prompt, max_tokens=700)
    if ai_reply:
        return {
            "subject": clean_subject,
            "mode": clean_mode,
            "answer": ai_reply,
            "used_ai": True,
        }

    # Lightweight rule-based fallback using domain knowledge base
    topics = STUDY_KNOWLEDGE_BASE.get(clean_subject, [])
    best_topic = topics[0] if topics else None
    best_score = -1.0
    for topic in topics:
        score = compute_similarity(
            clean_question,
            f"{topic['title']} {topic['explanation']}",
            keywords=topic["keywords"],
        )
        if score > best_score:
            best_score = score
            best_topic = topic

    if not best_topic:
        return {
            "subject": clean_subject,
            "mode": clean_mode,
            "answer": f"No built-in study notes found for {clean_subject}. Please try another topic.",
            "used_ai": False,
        }

    if clean_mode == "notes":
        body = (
            f"Short Revision Notes — {best_topic['title']} ({clean_subject}):\n\n"
            f"{best_topic['notes']}"
        )
    elif clean_mode == "simple":
        body = (
            f"Simple Explanation — {best_topic['title']} ({clean_subject}):\n\n"
            f"{best_topic['simple']}\n\nKey Takeaways:\n{best_topic['notes']}"
        )
    elif clean_mode == "code":
        body = (
            f"Practical / Code Example — {best_topic['title']} ({clean_subject}):\n\n"
            f"{best_topic['code']}\n\nConcept Summary:\n{best_topic['explanation']}"
        )
    elif clean_mode == "exam_prep":
        body = (
            f"Exam Preparation Suggestions — {best_topic['title']} ({clean_subject}):\n\n"
            f"• Focus Area: {best_topic['exam_prep']}\n\n"
            f"Quick Revision Checklist:\n{best_topic['notes']}"
        )
    else:
        body = (
            f"{best_topic['title']} ({clean_subject}):\n\n"
            f"{best_topic['explanation']}\n\n"
            f"Key Notes:\n{best_topic['notes']}\n\n"
            f"Example:\n{best_topic['code']}\n\n"
            f"Exam Tip: {best_topic['exam_prep']}"
        )

    return {
        "subject": clean_subject,
        "mode": clean_mode,
        "answer": body,
        "used_ai": False,
    }


def summarize_notice(title: str, description: str) -> dict:
    """Summarize an existing notice strictly from its original text (zero invention)."""
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()

    if not clean_desc:
        return {
            "summary": clean_title or "No notice content available.",
            "dates": [],
            "eligibility": [],
            "used_ai": False,
        }

    # Extractive facts always verified from original text
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", clean_desc)
        if s.strip()
    ]
    date_pattern = re.compile(
        r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{0,4}|"
        r"\d{1,2}/\d{1,2}/\d{2,4}|"
        r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)|"
        r"\d{1,2}:\d{2}\s*(?:AM|PM)|before\s+[^.,;]+|by\s+this\s+\w+)\b",
        re.IGNORECASE,
    )
    extracted_dates = []
    for match in date_pattern.findall(clean_desc):
        cleaned_match = match.strip()
        if cleaned_match and cleaned_match not in extracted_dates:
            extracted_dates.append(cleaned_match)

    eligibility_keywords = ("eligible", "eligibility", "must", "minimum", "semester", "students", "required", "attendance")
    eligibility_lines = [
        s for s in sentences if any(kw in s.lower() for kw in eligibility_keywords)
    ][:3]

    # Try Gemini strictly grounded in original notice text
    gemini_prompt = (
        "Summarize the college notice below in 2 concise sentences. "
        "STRICT RULE: Use ONLY facts explicitly written in the notice text. "
        "Do NOT invent any dates, rules, or eligibility requirements.\n\n"
        f"Title: {clean_title}\n"
        f"Notice: {clean_desc}"
    )
    ai_summary = _call_gemini(gemini_prompt, max_tokens=220)
    if ai_summary:
        return {
            "summary": ai_summary,
            "dates": extracted_dates[:5],
            "eligibility": eligibility_lines,
            "used_ai": True,
        }

    # Extractive rule-based summary (first 2 key sentences)
    extractive = " ".join(sentences[:2]) if sentences else clean_desc[:220]
    return {
        "summary": extractive,
        "dates": extracted_dates[:5],
        "eligibility": eligibility_lines,
        "used_ai": False,
    }
