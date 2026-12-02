import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KLAUSURTRAINER_DATA_DIR", str(BASE_DIR / "data")))
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "klausurtrainer.db"

DEFAULT_GCLOUD_PROJECT = "project-df2fe948-df46-4ab2-b7d"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE IF NOT EXISTS presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                notebook_id TEXT NOT NULL,
                notebook_name TEXT NOT NULL,
                config_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notebook_id TEXT NOT NULL,
                doc_type TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                extracted_text TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notebook_id TEXT NOT NULL,
                notebook_name TEXT NOT NULL,
                title TEXT NOT NULL,
                exam_format TEXT NOT NULL,
                mode TEXT NOT NULL,
                duration_sec INTEGER NOT NULL,
                elapsed_sec INTEGER NOT NULL DEFAULT 0,
                score REAL,
                max_score REAL,
                grade REAL,
                config_json TEXT NOT NULL,
                exam_json TEXT NOT NULL,
                answers_json TEXT NOT NULL,
                grading_json TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS topic_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                attempt_id INTEGER NOT NULL,
                notebook_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                earned REAL NOT NULL,
                possible REAL NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agy_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                payload_json TEXT NOT NULL,
                result_json TEXT,
                attempt_id INTEGER,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS exam_dates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notebook_id TEXT NOT NULL,
                notebook_name TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                target_grade REAL DEFAULT 2.0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_flashcards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                front_md TEXT NOT NULL,
                back_md TEXT NOT NULL,
                mastered INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            ("gcloud_project", DEFAULT_GCLOUD_PROJECT),
        )
        conn.commit()


def calculate_hsd_grade(score: float, max_score: float) -> float:
    if max_score <= 0:
        return 5.0
    pct = (score / max_score) * 100.0
    if pct >= 95.0:
        return 1.0
    if pct >= 90.0:
        return 1.3
    if pct >= 85.0:
        return 1.7
    if pct >= 80.0:
        return 2.0
    if pct >= 75.0:
        return 2.3
    if pct >= 70.0:
        return 2.7
    if pct >= 65.0:
        return 3.0
    if pct >= 60.0:
        return 3.3
    if pct >= 55.0:
        return 3.7
    if pct >= 50.0:
        return 4.0
    return 5.0


def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


def get_gemini_api_key() -> str:
    return (get_setting("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()


def get_gcloud_project() -> str:
    return (get_setting("gcloud_project") or DEFAULT_GCLOUD_PROJECT).strip()


def list_presets() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM presets ORDER BY id DESC").fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "notebook_id": r["notebook_id"],
                "notebook_name": r["notebook_name"],
                "config": json.loads(r["config_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def create_preset(name: str, notebook_id: str, notebook_name: str, config: dict[str, Any]) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO presets (name, notebook_id, notebook_name, config_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, notebook_id, notebook_name, json.dumps(config), now),
        )
        conn.commit()
        return {
            "id": cur.lastrowid,
            "name": name,
            "notebook_id": notebook_id,
            "notebook_name": notebook_name,
            "config": config,
            "created_at": now,
        }


def delete_preset(preset_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
        conn.commit()


def add_document(
    notebook_id: str,
    doc_type: str,
    filename: str,
    stored_path: str,
    extracted_text: str,
) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO documents (notebook_id, doc_type, filename, stored_path, extracted_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (notebook_id, doc_type, filename, stored_path, extracted_text, now),
        )
        conn.commit()
        return {
            "id": cur.lastrowid,
            "notebook_id": notebook_id,
            "doc_type": doc_type,
            "filename": filename,
            "stored_path": stored_path,
            "has_text": bool(extracted_text),
            "created_at": now,
        }


def list_documents(notebook_id: str) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE notebook_id = ? ORDER BY id DESC", (notebook_id,)
        ).fetchall()
        return [
            {
                "id": r["id"],
                "notebook_id": r["notebook_id"],
                "doc_type": r["doc_type"],
                "filename": r["filename"],
                "stored_path": r["stored_path"],
                "extracted_text": r["extracted_text"] or "",
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def create_attempt(
    notebook_id: str,
    notebook_name: str,
    title: str,
    exam_format: str,
    mode: str,
    duration_sec: int,
    config: dict[str, Any],
    exam: dict[str, Any],
) -> int:
    now = utc_now()
    max_score = sum(float(q.get("points", 1.0)) for q in exam.get("questions", []))
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO attempts (
                notebook_id, notebook_name, title, exam_format, mode, duration_sec,
                elapsed_sec, max_score, config_json, exam_json, answers_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                notebook_id,
                notebook_name,
                title,
                exam_format,
                mode,
                duration_sec,
                max_score,
                json.dumps(config),
                json.dumps(exam),
                json.dumps({"answers": {}, "flags": [], "scratchpads": {}}),
                now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_attempt(attempt_id: int) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
        if not r:
            return None
        return {
            "id": r["id"],
            "notebook_id": r["notebook_id"],
            "notebook_name": r["notebook_name"],
            "title": r["title"],
            "exam_format": r["exam_format"],
            "mode": r["mode"],
            "duration_sec": r["duration_sec"],
            "elapsed_sec": r["elapsed_sec"],
            "score": r["score"],
            "max_score": r["max_score"],
            "grade": r["grade"],
            "config": json.loads(r["config_json"]),
            "exam": json.loads(r["exam_json"]),
            "answers": json.loads(r["answers_json"]),
            "grading": json.loads(r["grading_json"]) if r["grading_json"] else None,
            "created_at": r["created_at"],
            "completed_at": r["completed_at"],
        }


def list_open_attempts() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, notebook_id, notebook_name, title, exam_format, mode, duration_sec,
                   elapsed_sec, max_score, exam_json, answers_json, created_at
            FROM attempts
            WHERE completed_at IS NULL
            ORDER BY id DESC
            LIMIT 12
            """
        ).fetchall()
        out = []
        for r in rows:
            exam = json.loads(r["exam_json"])
            ans = json.loads(r["answers_json"]).get("answers", {})
            total_q = len(exam.get("questions", []))
            answered_q = sum(1 for v in ans.values() if v)
            out.append(
                {
                    "id": r["id"],
                    "notebook_id": r["notebook_id"],
                    "notebook_name": r["notebook_name"],
                    "title": r["title"],
                    "exam_format": r["exam_format"],
                    "mode": r["mode"],
                    "duration_sec": r["duration_sec"],
                    "elapsed_sec": r["elapsed_sec"],
                    "max_score": r["max_score"],
                    "total_questions": total_q,
                    "answered_questions": answered_q,
                    "created_at": r["created_at"],
                }
            )
        return out


def delete_attempt(attempt_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM topic_stats WHERE attempt_id = ?", (attempt_id,))
        conn.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
        conn.commit()


def save_attempt_progress(attempt_id: int, answers_payload: dict[str, Any], elapsed_sec: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE attempts SET answers_json = ?, elapsed_sec = ? WHERE id = ?",
            (json.dumps(answers_payload), int(elapsed_sec), attempt_id),
        )
        conn.commit()


def complete_attempt(
    attempt_id: int,
    notebook_id: str,
    score: float,
    max_score: float,
    grade: float,
    answers_payload: dict[str, Any],
    grading: dict[str, Any],
    elapsed_sec: int,
    topic_entries: list[tuple[str, float, float]],
) -> None:
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE attempts
            SET score = ?, max_score = ?, grade = ?, answers_json = ?, grading_json = ?,
                elapsed_sec = ?, completed_at = ?
            WHERE id = ?
            """,
            (
                score,
                max_score,
                grade,
                json.dumps(answers_payload),
                json.dumps(grading),
                int(elapsed_sec),
                now,
                attempt_id,
            ),
        )
        conn.execute("DELETE FROM topic_stats WHERE attempt_id = ?", (attempt_id,))
        for topic, earned, possible in topic_entries:
            conn.execute(
                """
                INSERT INTO topic_stats (attempt_id, notebook_id, topic, earned, possible, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (attempt_id, notebook_id, topic, earned, possible, now),
            )
        conn.commit()


def get_stats(notebook_id: Optional[str] = None) -> dict[str, Any]:
    with get_conn() as conn:
        if notebook_id:
            rows = conn.execute(
                """
                SELECT id, notebook_id, notebook_name, title, exam_format, score, max_score, grade, completed_at, created_at
                FROM attempts WHERE completed_at IS NOT NULL AND notebook_id = ?
                ORDER BY id ASC
                """,
                (notebook_id,),
            ).fetchall()
            trows = conn.execute(
                """
                SELECT topic, SUM(earned) AS earned, SUM(possible) AS possible, COUNT(*) AS cnt
                FROM topic_stats WHERE notebook_id = ?
                GROUP BY topic
                """,
                (notebook_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, notebook_id, notebook_name, title, exam_format, score, max_score, grade, completed_at, created_at
                FROM attempts WHERE completed_at IS NOT NULL
                ORDER BY id ASC
                """
            ).fetchall()
            trows = conn.execute(
                """
                SELECT topic, SUM(earned) AS earned, SUM(possible) AS possible, COUNT(*) AS cnt
                FROM topic_stats
                GROUP BY topic
                """
            ).fetchall()

        history = [
            {
                "id": r["id"],
                "notebook_id": r["notebook_id"],
                "notebook_name": r["notebook_name"],
                "title": r["title"],
                "exam_format": r["exam_format"],
                "score": r["score"],
                "max_score": r["max_score"],
                "grade": r["grade"],
                "pct": round((r["score"] / r["max_score"]) * 100, 1) if r["max_score"] else 0.0,
                "completed_at": r["completed_at"],
            }
            for r in rows
        ]

        weak_topics = []
        for tr in trows:
            poss = float(tr["possible"] or 0.0)
            earn = float(tr["earned"] or 0.0)
            acc = (earn / poss) * 100.0 if poss > 0 else 0.0
            weak_topics.append(
                {
                    "topic": tr["topic"],
                    "earned": round(earn, 2),
                    "possible": round(poss, 2),
                    "accuracy": round(acc, 1),
                    "attempts": tr["cnt"],
                }
            )
        weak_topics.sort(key=lambda x: x["accuracy"])

        return {"history": history, "weak_topics": weak_topics}


def create_agy_job(job_type: str, payload: dict[str, Any], attempt_id: Optional[int] = None) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO agy_jobs (job_type, status, payload_json, attempt_id, created_at)
            VALUES (?, 'pending', ?, ?, ?)
            """,
            (job_type, json.dumps(payload), attempt_id, now),
        )
        conn.commit()
        return get_agy_job(int(cur.lastrowid)) or {}


def get_agy_job(job_id: int) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM agy_jobs WHERE id = ?", (job_id,)).fetchone()
        if not r:
            return None
        return {
            "id": r["id"],
            "job_type": r["job_type"],
            "status": r["status"],
            "payload": json.loads(r["payload_json"]),
            "result": json.loads(r["result_json"]) if r["result_json"] else None,
            "attempt_id": r["attempt_id"],
            "created_at": r["created_at"],
            "completed_at": r["completed_at"],
        }


def list_pending_agy_jobs() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM agy_jobs WHERE status = 'pending' ORDER BY id ASC").fetchall()
        return [
            {
                "id": r["id"],
                "job_type": r["job_type"],
                "status": r["status"],
                "payload": json.loads(r["payload_json"]),
                "attempt_id": r["attempt_id"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def complete_agy_job(job_id: int, result: dict[str, Any], attempt_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE agy_jobs
            SET status = 'done', result_json = ?, attempt_id = COALESCE(?, attempt_id), completed_at = ?
            WHERE id = ?
            """,
            (json.dumps(result), attempt_id, now, job_id),
        )
        conn.commit()
    return get_agy_job(job_id)


def list_exam_dates() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM exam_dates ORDER BY exam_date ASC").fetchall()
        return [
            {
                "id": r["id"],
                "notebook_id": r["notebook_id"],
                "notebook_name": r["notebook_name"],
                "exam_date": r["exam_date"],
                "target_grade": r["target_grade"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def upsert_exam_date(notebook_id: str, notebook_name: str, exam_date: str, target_grade: float = 2.0) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM exam_dates WHERE notebook_id = ?", (notebook_id,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE exam_dates SET notebook_name = ?, exam_date = ?, target_grade = ? WHERE id = ?",
                (notebook_name, exam_date, target_grade, existing["id"]),
            )
            eid = existing["id"]
        else:
            cur = conn.execute(
                "INSERT INTO exam_dates (notebook_id, notebook_name, exam_date, target_grade, created_at) VALUES (?, ?, ?, ?, ?)",
                (notebook_id, notebook_name, exam_date, target_grade, now),
            )
            eid = int(cur.lastrowid)
        conn.commit()
        r = conn.execute("SELECT * FROM exam_dates WHERE id = ?", (eid,)).fetchone()
        return dict(r)


def delete_exam_date(exam_date_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM exam_dates WHERE id = ?", (exam_date_id,))
        conn.commit()


def list_custom_flashcards(subject: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if subject:
            rows = conn.execute(
                "SELECT * FROM custom_flashcards WHERE subject = ? ORDER BY id DESC", (subject,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM custom_flashcards ORDER BY id DESC").fetchall()
        return [
            {
                "id": r["id"],
                "subject": r["subject"],
                "front": r["front_md"],
                "back": r["back_md"],
                "mastered": bool(r["mastered"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def add_custom_flashcard(subject: str, front_md: str, back_md: str) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO custom_flashcards (subject, front_md, back_md, mastered, created_at) VALUES (?, ?, ?, 0, ?)",
            (subject, front_md, back_md, now),
        )
        conn.commit()
        return {
            "id": int(cur.lastrowid),
            "subject": subject,
            "front": front_md,
            "back": back_md,
            "mastered": False,
            "created_at": now,
        }


def toggle_flashcard_mastered(card_id: int, mastered: bool) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE custom_flashcards SET mastered = ? WHERE id = ?", (1 if mastered else 0, card_id))
        conn.commit()


def delete_custom_flashcard(card_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM custom_flashcards WHERE id = ?", (card_id,))
        conn.commit()


def list_mistakes(notebook_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if notebook_id:
            rows = conn.execute(
                """
                SELECT id, notebook_id, notebook_name, title, exam_json, answers_json, grading_json, completed_at
                FROM attempts WHERE completed_at IS NOT NULL AND notebook_id = ?
                ORDER BY id DESC LIMIT 25
                """,
                (notebook_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, notebook_id, notebook_name, title, exam_json, answers_json, grading_json, completed_at
                FROM attempts WHERE completed_at IS NOT NULL
                ORDER BY id DESC LIMIT 25
                """
            ).fetchall()

        mistakes: list[dict[str, Any]] = []
        seen_titles: set[str] = set()
        for r in rows:
            exam = json.loads(r["exam_json"])
            answers = json.loads(r["answers_json"]).get("answers", {})
            results = (json.loads(r["grading_json"]) if r["grading_json"] else {}).get("results", {})
            for q in exam.get("questions", []):
                qid = q.get("id")
                res = results.get(qid)
                if not res:
                    continue
                earned = float(res.get("earned", 0.0))
                possible = float(res.get("possible", q.get("points", 1.0)))
                if earned < possible:
                    dedup_key = f"{r['notebook_id']}:{q.get('title', qid)}"
                    if dedup_key in seen_titles:
                        continue
                    seen_titles.add(dedup_key)
                    mistakes.append(
                        {
                            "attempt_id": r["id"],
                            "notebook_id": r["notebook_id"],
                            "notebook_name": r["notebook_name"],
                            "exam_title": r["title"],
                            "question": q,
                            "user_answer": answers.get(qid),
                            "earned": earned,
                            "possible": possible,
                            "feedback": res.get("feedback", ""),
                            "completed_at": r["completed_at"],
                        }
                    )
        return mistakes[:30]


