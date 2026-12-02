import math
import socket
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pypdf import PdfReader

from ai_engine import generate_exam_with_ai, grade_written_answer, tutor_chat
from db import (
    BASE_DIR,
    UPLOADS_DIR,
    add_custom_flashcard,
    add_document,
    calculate_hsd_grade,
    complete_agy_job,
    complete_attempt,
    create_agy_job,
    create_attempt,
    create_preset,
    delete_attempt,
    delete_custom_flashcard,
    delete_exam_date,
    delete_preset,
    get_agy_job,
    get_attempt,
    get_gcloud_project,
    get_gemini_api_key,
    get_stats,
    init_db,
    list_custom_flashcards,
    list_documents,
    list_exam_dates,
    list_mistakes,
    list_open_attempts,
    list_pending_agy_jobs,
    list_presets,
    save_attempt_progress,
    set_setting,
    toggle_flashcard_mastered,
    upsert_exam_date,
)
from notebook_client import check_gcloud_status, list_notebooks, list_sources

STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="HSD Klausurtrainer")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_middleware(request, call_next):
    path = "/" + request.scope.get("path", "").lstrip("/")
    if path.startswith("/v2/"):
        request.scope["path"] = path[3:] or "/"
    elif path == "/v2":
        request.scope["path"] = "/"
    else:
        request.scope["path"] = path
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.on_event("startup")
def _startup() -> None:
    init_db()
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _extract_pdf_text(path: Path) -> str:
    try:
        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages[:25]:
            txt = page.extract_text() or ""
            if txt.strip():
                chunks.append(txt.strip())
        return "\n\n".join(chunks)
    except Exception:
        return ""


class SettingsPayload(BaseModel):
    gemini_api_key: Optional[str] = None
    gcloud_project: Optional[str] = None


class PresetPayload(BaseModel):
    name: str
    notebook_id: str
    notebook_name: str
    config: dict[str, Any]


class GenerateExamPayload(BaseModel):
    notebook_id: str
    notebook_name: str
    source_names: list[str] = []
    exam_format: str = "eklausur"  # eklausur | written
    mode: str = "exam"  # exam | training
    duration_min: int = 45
    num_questions: int = 8
    difficulty: str = "Klausurniveau"
    question_types: list[str] = ["calculated", "multichoice", "ordering", "ddmarker"]
    weak_spot: bool = False


class SaveProgressPayload(BaseModel):
    answers: dict[str, Any] = {}
    flags: list[str] = []
    scratchpads: dict[str, str] = {}
    elapsed_sec: int = 0


class SubmitExamPayload(BaseModel):
    answers: dict[str, Any] = {}
    flags: list[str] = []
    scratchpads: dict[str, str] = {}
    elapsed_sec: int = 0


class TutorPayload(BaseModel):
    attempt_id: int
    question_id: str
    history: list[dict[str, str]] = []
    message: str


@app.get("/api/info")
def api_info() -> dict[str, Any]:
    lan_ip = _get_lan_ip()
    return {
        "lan_url": f"http://{lan_ip}:8765",
        "local_url": "http://localhost:8765",
        "gemini_configured": bool(get_gemini_api_key()),
        "gcloud": check_gcloud_status(),
    }


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    key = get_gemini_api_key()
    masked = f"{key[:6]}...{key[-4:]}" if len(key) > 10 else ("gesetzt" if key else "")
    return {
        "gemini_configured": bool(key),
        "gemini_key_masked": masked,
        "gcloud_project": get_gcloud_project(),
    }


@app.post("/api/settings")
def api_save_settings(payload: SettingsPayload) -> dict[str, Any]:
    if payload.gemini_api_key is not None:
        set_setting("gemini_api_key", payload.gemini_api_key.strip())
    if payload.gcloud_project is not None and payload.gcloud_project.strip():
        set_setting("gcloud_project", payload.gcloud_project.strip())
    return {"ok": True, "gemini_configured": bool(get_gemini_api_key())}


@app.get("/api/notebooks")
async def api_notebooks() -> dict[str, Any]:
    try:
        items = await list_notebooks()
        return {"notebooks": items}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/notebooks/{notebook_id}/sources")
async def api_notebook_sources(notebook_id: str) -> dict[str, Any]:
    try:
        items = await list_sources(notebook_id)
        return {"sources": items}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/presets")
def api_list_presets() -> dict[str, Any]:
    return {"presets": list_presets()}


@app.post("/api/presets")
def api_create_preset(payload: PresetPayload) -> dict[str, Any]:
    return {"preset": create_preset(payload.name, payload.notebook_id, payload.notebook_name, payload.config)}


@app.delete("/api/presets/{preset_id}")
def api_delete_preset(preset_id: int) -> dict[str, Any]:
    delete_preset(preset_id)
    return {"ok": True}


@app.get("/api/documents/{notebook_id}")
def api_list_documents(notebook_id: str) -> dict[str, Any]:
    docs = list_documents(notebook_id)
    for d in docs:
        d["url"] = f"/uploads/{Path(d['stored_path']).name}"
        d.pop("extracted_text", None)
    return {"documents": docs}


@app.post("/api/documents/upload")
async def api_upload_document(
    notebook_id: str = Form(...),
    doc_type: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    if doc_type not in ("formula_sheet", "past_exam"):
        raise HTTPException(status_code=400, detail="doc_type must be formula_sheet or past_exam")
    ext = Path(file.filename or "upload.bin").suffix.lower() or ".bin"
    unique_name = f"{doc_type}_{notebook_id[:8]}_{uuid.uuid4().hex[:8]}{ext}"
    dest = UPLOADS_DIR / unique_name
    content = await file.read()
    dest.write_bytes(content)

    extracted = _extract_pdf_text(dest) if ext == ".pdf" else ""
    doc = add_document(notebook_id, doc_type, file.filename or unique_name, str(dest), extracted)
    doc["url"] = f"/uploads/{unique_name}"
    return {"document": doc}


@app.post("/api/exams/generate")
async def api_generate_exam(payload: GenerateExamPayload) -> dict[str, Any]:
    docs = list_documents(payload.notebook_id)
    past_texts: list[str] = []
    past_images: list[tuple[bytes, str]] = []
    for d in docs:
        if d["doc_type"] == "past_exam":
            if d["extracted_text"]:
                past_texts.append(d["extracted_text"])
            p = Path(d["stored_path"])
            if p.exists() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                past_images.append((p.read_bytes(), mime))

    weak_topics: list[str] = []
    if payload.weak_spot:
        stats = get_stats(payload.notebook_id)
        weak_topics = [t["topic"] for t in stats["weak_topics"][:3] if t["accuracy"] < 80.0]

    exam = await generate_exam_with_ai(
        notebook_name=payload.notebook_name,
        source_names=payload.source_names,
        past_exam_texts=past_texts,
        past_exam_images=past_images,
        num_questions=max(1, min(20, payload.num_questions)),
        difficulty=payload.difficulty,
        exam_format=payload.exam_format,
        question_types=payload.question_types,
        weak_topics=weak_topics,
    )

    if payload.weak_spot:
        exam["title"] = f"Schwächen-Booster – {payload.notebook_name}"

    duration_sec = max(0, payload.duration_min * 60)
    attempt_id = create_attempt(
        notebook_id=payload.notebook_id,
        notebook_name=payload.notebook_name,
        title=exam["title"],
        exam_format=payload.exam_format,
        mode=payload.mode,
        duration_sec=duration_sec,
        config=payload.model_dump(),
        exam=exam,
    )
    return {"attempt": get_attempt(attempt_id)}


@app.get("/api/exams/open")
def api_open_attempts() -> dict[str, Any]:
    return {"attempts": list_open_attempts()}


@app.delete("/api/exams/{attempt_id}")
def api_delete_attempt(attempt_id: int) -> dict[str, Any]:
    delete_attempt(attempt_id)
    return {"ok": True}


@app.get("/api/exams/{attempt_id}")
def api_get_attempt(attempt_id: int) -> dict[str, Any]:
    att = get_attempt(attempt_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return {"attempt": att}


@app.post("/api/exams/{attempt_id}/save")
def api_save_attempt(attempt_id: int, payload: SaveProgressPayload) -> dict[str, Any]:
    att = get_attempt(attempt_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    save_attempt_progress(
        attempt_id,
        {"answers": payload.answers, "flags": payload.flags, "scratchpads": payload.scratchpads},
        payload.elapsed_sec,
    )
    return {"ok": True}


@app.post("/api/exams/{attempt_id}/upload-handwriting/{question_id}")
async def api_upload_handwriting(
    attempt_id: int,
    question_id: str,
    file: UploadFile = File(...),
) -> dict[str, Any]:
    att = get_attempt(attempt_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    ext = Path(file.filename or "photo.jpg").suffix.lower() or ".jpg"
    fname = f"hw_{attempt_id}_{question_id}_{uuid.uuid4().hex[:6]}{ext}"
    dest = UPLOADS_DIR / fname
    content = await file.read()
    dest.write_bytes(content)

    ans_obj = att["answers"]
    answers = ans_obj.get("answers", {})
    q_ans = answers.get(question_id, {})
    if not isinstance(q_ans, dict):
        q_ans = {"text": str(q_ans)}
    q_ans["image_url"] = f"/uploads/{fname}"
    q_ans["image_path"] = str(dest)
    answers[question_id] = q_ans
    ans_obj["answers"] = answers
    save_attempt_progress(attempt_id, ans_obj, att["elapsed_sec"])
    return {"image_url": f"/uploads/{fname}"}


def _grade_calculated(q: dict[str, Any], ans: Any) -> tuple[float, bool, str]:
    pts = float(q.get("points", 1.0))
    cfg = q.get("config", {})
    expected = float(cfg.get("expected_value", 0.0))
    expected_unit = cfg.get("expected_unit", "")
    units = cfg.get("units", [])
    tol_rel = float(cfg.get("tolerance_rel", 0.02))
    tol_abs = float(cfg.get("tolerance_abs", 0.0))

    if not isinstance(ans, dict):
        return 0.0, False, "Keine Antwort eingegeben."

    raw_val = str(ans.get("value", "")).strip().replace(",", ".")
    chosen_unit = ans.get("unit", "")
    if not raw_val:
        return 0.0, False, "Kein Zahlenwert eingegeben."

    try:
        num = float(raw_val)
    except ValueError:
        return 0.0, False, f"Ungültiger Zahlenwert: '{raw_val}'."

    factor = 1.0
    if units:
        if not chosen_unit:
            return 0.0, False, "Bitte auch eine Einheit auswählen."
        match = next((u for u in units if u["label"] == chosen_unit), None)
        if not match:
            return 0.0, False, f"Unbekannte Einheit: {chosen_unit}"
        factor = float(match["factor"])

    user_in_expected = num * factor
    allowed_diff = max(abs(expected) * tol_rel, tol_abs, 1e-6)
    diff = abs(user_in_expected - expected)
    if diff <= allowed_diff:
        return pts, True, f"Richtig! ({num} {chosen_unit or expected_unit})"
    return (
        0.0,
        False,
        f"Abweichung zu groß: Deine Eingabe {num} {chosen_unit or expected_unit} entspricht {user_in_expected:.4g} {expected_unit}, erwartet: {expected} {expected_unit}.",
    )


def _grade_multichoice(q: dict[str, Any], ans: Any) -> tuple[float, bool, str]:
    pts = float(q.get("points", 2.0))
    cfg = q.get("config", {})
    correct = set(cfg.get("correct_ids", []))
    selected = set(ans if isinstance(ans, list) else [])
    if not selected:
        return 0.0, False, "Keine Option ausgewählt."

    # Moodle partial credit: +1/N_correct per right choice, -1/N_correct per wrong choice, min 0
    n = max(1, len(correct))
    right_hits = len(selected & correct)
    wrong_hits = len(selected - correct)
    frac = max(0.0, (right_hits - wrong_hits) / n)
    earned = round(pts * frac, 2)
    is_ok = selected == correct
    return earned, is_ok, f"{right_hits}/{len(correct)} richtige gewählt, {wrong_hits} falsche."


def _grade_ordering(q: dict[str, Any], ans: Any) -> tuple[float, bool, str]:
    pts = float(q.get("points", 2.0))
    correct_order = q.get("config", {}).get("correct_order", [])
    user_order = ans if isinstance(ans, list) else []
    if not user_order or len(user_order) != len(correct_order):
        return 0.0, False, "Reihenfolge unvollständig."
    matches = sum(1 for a, b in zip(user_order, correct_order) if a == b)
    earned = round(pts * (matches / max(1, len(correct_order))), 2)
    return earned, matches == len(correct_order), f"{matches} von {len(correct_order)} Positionen korrekt."


def _grade_ddmarker(q: dict[str, Any], ans: Any) -> tuple[float, bool, str]:
    pts = float(q.get("points", 2.0))
    markers = q.get("config", {}).get("markers", [])
    if not isinstance(ans, dict) or "f" not in ans:
        return 0.0, False, "Kein Marker auf dem Diagramm gesetzt."
    try:
        placed_f = float(ans["f"])
    except (ValueError, TypeError):
        return 0.0, False, "Ungültige Marker-Position."

    target_f = float(markers[0].get("target_f", q.get("config", {}).get("f_g", 100.0))) if markers else 100.0
    tol_decades = float(markers[0].get("tol_decades", 0.22)) if markers else 0.22
    dec_err = abs(math.log10(max(placed_f, 1e-3)) - math.log10(max(target_f, 1e-3)))
    if dec_err <= tol_decades:
        return pts, True, f"Treffer! Markiert bei {placed_f:.1f} Hz (Soll: {target_f} Hz)."
    if dec_err <= tol_decades * 1.8:
        half = round(pts * 0.5, 2)
        return half, False, f"Knapp daneben: {placed_f:.1f} Hz (Soll: {target_f} Hz) – Teilpunkte vergeben."
    return 0.0, False, f"Markiert bei {placed_f:.1f} Hz, die Grenzfrequenz liegt bei {target_f} Hz."


@app.post("/api/exams/{attempt_id}/submit")
async def api_submit_exam(attempt_id: int, payload: SubmitExamPayload) -> dict[str, Any]:
    att = get_attempt(attempt_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")

    exam = att["exam"]
    questions = exam.get("questions", [])
    saved_answers = att["answers"].get("answers", {})
    # Merge latest submission answers while keeping any uploaded image paths
    merged_answers = dict(saved_answers)
    for qid, val in payload.answers.items():
        if isinstance(val, dict) and isinstance(merged_answers.get(qid), dict):
            prev = dict(merged_answers[qid])
            prev.update(val)
            merged_answers[qid] = prev
        else:
            merged_answers[qid] = val

    total_score = 0.0
    max_score = 0.0
    results: dict[str, Any] = {}
    topic_entries: list[tuple[str, float, float]] = []

    for q in questions:
        qid = q["id"]
        qtype = q["type"]
        pts = float(q.get("points", 1.0))
        max_score += pts
        ans = merged_answers.get(qid)

        if qtype == "calculated":
            earned, is_ok, feedback = _grade_calculated(q, ans)
        elif qtype == "multichoice":
            earned, is_ok, feedback = _grade_multichoice(q, ans)
        elif qtype == "ordering":
            earned, is_ok, feedback = _grade_ordering(q, ans)
        elif qtype == "ddmarker":
            earned, is_ok, feedback = _grade_ddmarker(q, ans)
        else:
            text_ans = ans.get("text", "") if isinstance(ans, dict) else str(ans or "")
            img_bytes = None
            img_mime = None
            if isinstance(ans, dict) and ans.get("image_path"):
                p = Path(ans["image_path"])
                if p.exists():
                    img_bytes = p.read_bytes()
                    img_mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            res_w = await grade_written_answer(q, text_ans, img_bytes, img_mime)
            earned = float(res_w["earned"])
            is_ok = bool(res_w["is_correct"])
            feedback = res_w["feedback"]

        total_score += earned
        results[qid] = {
            "earned": round(earned, 2),
            "possible": pts,
            "is_correct": is_ok,
            "feedback": feedback,
        }
        topic_entries.append((q.get("topic", att["notebook_name"]), earned, pts))

    total_score = round(total_score, 2)
    max_score = round(max_score, 2)
    grade = calculate_hsd_grade(total_score, max_score)

    answers_payload = {
        "answers": merged_answers,
        "flags": payload.flags,
        "scratchpads": payload.scratchpads,
    }
    grading = {"results": results, "total_score": total_score, "max_score": max_score, "grade": grade}

    complete_attempt(
        attempt_id=attempt_id,
        notebook_id=att["notebook_id"],
        score=total_score,
        max_score=max_score,
        grade=grade,
        answers_payload=answers_payload,
        grading=grading,
        elapsed_sec=payload.elapsed_sec,
        topic_entries=topic_entries,
    )

    return {"attempt": get_attempt(attempt_id)}


@app.post("/api/tutor")
async def api_tutor(payload: TutorPayload) -> dict[str, Any]:
    att = get_attempt(payload.attempt_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    questions = att["exam"].get("questions", [])
    q = next((x for x in questions if x["id"] == payload.question_id), None)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    user_ans = att["answers"].get("answers", {}).get(payload.question_id)
    fb = (att.get("grading") or {}).get("results", {}).get(payload.question_id, {}).get("feedback", "")
    reply = await tutor_chat(
        notebook_name=att["notebook_name"],
        question=q,
        user_answer=user_ans,
        grading_feedback=fb,
        history=payload.history,
        user_message=payload.message,
    )
    return {"reply": reply}


@app.get("/api/stats")
def api_stats(notebook_id: Optional[str] = None) -> dict[str, Any]:
    return get_stats(notebook_id)


@app.get("/api/mistakes")
def api_mistakes(notebook_id: Optional[str] = None) -> dict[str, Any]:
    return {"mistakes": list_mistakes(notebook_id)}


class ExamDatePayload(BaseModel):
    notebook_id: str
    notebook_name: str
    exam_date: str
    target_grade: float = 2.0


@app.get("/api/exam-dates")
def api_list_exam_dates() -> dict[str, Any]:
    return {"exam_dates": list_exam_dates()}


@app.post("/api/exam-dates")
def api_upsert_exam_date(payload: ExamDatePayload) -> dict[str, Any]:
    return {"exam_date": upsert_exam_date(payload.notebook_id, payload.notebook_name, payload.exam_date, payload.target_grade)}


@app.delete("/api/exam-dates/{exam_date_id}")
def api_delete_exam_date(exam_date_id: int) -> dict[str, Any]:
    delete_exam_date(exam_date_id)
    return {"ok": True}


class FlashcardPayload(BaseModel):
    subject: str
    front: str
    back: str


class FlashcardPatchPayload(BaseModel):
    mastered: bool


@app.get("/api/flashcards")
def api_list_flashcards(subject: Optional[str] = None) -> dict[str, Any]:
    return {"flashcards": list_custom_flashcards(subject)}


@app.post("/api/flashcards")
def api_add_flashcard(payload: FlashcardPayload) -> dict[str, Any]:
    return {"flashcard": add_custom_flashcard(payload.subject, payload.front, payload.back)}


@app.patch("/api/flashcards/{card_id}")
def api_patch_flashcard(card_id: int, payload: FlashcardPatchPayload) -> dict[str, Any]:
    toggle_flashcard_mastered(card_id, payload.mastered)
    return {"ok": True}


@app.delete("/api/flashcards/{card_id}")
def api_delete_flashcard(card_id: int) -> dict[str, Any]:
    delete_custom_flashcard(card_id)
    return {"ok": True}


class CreateAgyJobPayload(BaseModel):
    job_type: str  # "generate_exam" | "grade_exam"
    payload: dict[str, Any] = {}
    attempt_id: Optional[int] = None


class CompleteAgyJobPayload(BaseModel):
    exam: Optional[dict[str, Any]] = None
    grading: Optional[dict[str, Any]] = None
    message: str = ""


def _normalize_and_validate_exam(exam: dict[str, Any], notebook_name: str = "Fach") -> dict[str, Any]:
    """Normalize common field aliases (e.g. prompt -> prompt_md) and reject broken exams."""
    questions = exam.get("questions")
    if not isinstance(questions, list) or not questions:
        raise HTTPException(status_code=422, detail="Exam must contain a non-empty 'questions' list.")

    normalized: list[dict[str, Any]] = []
    for idx, raw_q in enumerate(questions, start=1):
        if not isinstance(raw_q, dict):
            raise HTTPException(status_code=422, detail=f"Question #{idx} must be an object.")
        q = dict(raw_q)
        q["id"] = str(q.get("id") or f"q{idx}")
        q["type"] = str(q.get("type") or "written").strip()
        q["title"] = str(q.get("title") or f"Aufgabe {idx}").strip()
        q["topic"] = str(q.get("topic") or notebook_name).strip()
        try:
            q["points"] = float(q.get("points", 2.0))
        except (TypeError, ValueError):
            q["points"] = 2.0

        # Auto-map common LLM field aliases so prompts/solutions never render blank
        prompt_md = (
            q.get("prompt_md")
            or q.get("prompt")
            or q.get("question")
            or q.get("text")
            or q.get("stem")
            or ""
        )
        prompt_md = str(prompt_md).strip()
        if len(prompt_md) < 10:
            raise HTTPException(
                status_code=422,
                detail=f"Question '{q['id']}' is missing a valid 'prompt_md' (received < 10 chars).",
            )
        q["prompt_md"] = prompt_md

        solution_md = (
            q.get("solution_md")
            or q.get("solution")
            or q.get("answer")
            or q.get("explanation")
            or ""
        )
        q["solution_md"] = str(solution_md).strip()

        hints_list = q.get("hints") if isinstance(q.get("hints"), list) else []
        h1 = str(q.get("hint_1") or (hints_list[0] if len(hints_list) > 0 else "")).strip()
        h2 = str(q.get("hint_2") or (hints_list[1] if len(hints_list) > 1 else "")).strip()
        q["hint_1"] = h1 or "Überlegen Sie zuerst, welche Grundgleichung oder Methode aus der Formelsammlung passt."
        q["hint_2"] = h2 or "Prüfen Sie gegebene Parameter, Vorzeichen und Einheiten Schritt für Schritt."

        if q.get("diagram_svg"):
            svg_str = str(q["diagram_svg"]).strip()
            if "<svg" not in svg_str or "</svg>" not in svg_str:
                raise HTTPException(
                    status_code=422,
                    detail=f"Question '{q['id']}' has malformed 'diagram_svg' (missing <svg>...</svg>).",
                )
            q["diagram_svg"] = svg_str

        q.setdefault("params", {})
        cfg = q.get("config")
        if not isinstance(cfg, dict):
            cfg = {}
        if q["type"] == "written":
            cfg.setdefault("allow_photo", True)
            cfg.setdefault("rubric", [])
        q["config"] = cfg
        normalized.append(q)

    result = dict(exam)
    result["questions"] = normalized
    result.setdefault("generator_source", "agy_model")
    return result


@app.post("/api/agy/jobs")
def api_create_agy_job(req: CreateAgyJobPayload) -> dict[str, Any]:
    job = create_agy_job(req.job_type, req.payload, req.attempt_id)
    return {"job": job}


@app.get("/api/agy/jobs/pending")
def api_list_pending_agy_jobs() -> dict[str, Any]:
    return {"jobs": list_pending_agy_jobs()}


@app.get("/api/agy/jobs/{job_id}")
def api_get_agy_job(job_id: int) -> dict[str, Any]:
    job = get_agy_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job": job}


@app.post("/api/agy/jobs/{job_id}/complete")
def api_complete_agy_job(job_id: int, req: CompleteAgyJobPayload) -> dict[str, Any]:
    job = get_agy_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job["job_type"] == "generate_exam" and req.exam:
        cfg = job["payload"]
        nb_name = cfg.get("notebook_name", "Fach")
        exam = _normalize_and_validate_exam(req.exam, notebook_name=nb_name)
        duration_sec = max(0, int(cfg.get("duration_min", 45)) * 60)
        att_id = create_attempt(
            notebook_id=cfg.get("notebook_id", "manual"),
            notebook_name=nb_name,
            title=exam.get("title") or f"AGY Klausur – {nb_name}",
            exam_format=cfg.get("exam_format", "eklausur"),
            mode=cfg.get("mode", "exam"),
            duration_sec=duration_sec,
            config=cfg,
            exam=exam,
        )
        updated = complete_agy_job(job_id, {"attempt_id": att_id, "message": req.message}, attempt_id=att_id)
        return {"job": updated, "attempt": get_attempt(att_id)}

    if job["job_type"] == "grade_exam" and req.grading and job.get("attempt_id"):
        att = get_attempt(job["attempt_id"])
        if not att:
            raise HTTPException(status_code=404, detail="Attempt not found")
        results = req.grading.get("results", {})
        total_score = round(sum(float(r.get("earned", 0.0)) for r in results.values()), 2)
        max_score = round(sum(float(q.get("points", 1.0)) for q in att["exam"].get("questions", [])), 2)
        grade = calculate_hsd_grade(total_score, max_score)
        grading_obj = {"results": results, "total_score": total_score, "max_score": max_score, "grade": grade}
        topic_entries = [
            (q.get("topic", att["notebook_name"]), float(results.get(q["id"], {}).get("earned", 0.0)), float(q.get("points", 1.0)))
            for q in att["exam"].get("questions", [])
        ]
        complete_attempt(
            attempt_id=att["id"],
            notebook_id=att["notebook_id"],
            score=total_score,
            max_score=max_score,
            grade=grade,
            answers_payload=att["answers"],
            grading=grading_obj,
            elapsed_sec=att["elapsed_sec"],
            topic_entries=topic_entries,
        )
        updated = complete_agy_job(job_id, {"attempt_id": att["id"], "message": req.message}, attempt_id=att["id"])
        return {"job": updated, "attempt": get_attempt(att["id"])}

    updated = complete_agy_job(job_id, {"message": req.message})
    return {"job": updated}


UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")


@app.get("/")
@app.get("/v2")
def serve_index() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "index.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


app.mount("/", StaticFiles(directory=str(STATIC_DIR)), name="static")
