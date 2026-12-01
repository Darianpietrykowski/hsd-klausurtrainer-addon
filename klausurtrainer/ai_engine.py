import base64
import json
import re
from typing import Any, Optional

import httpx

from db import get_gemini_api_key
from question_bank import generate_parametric_exam

GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
)


def _extract_json(text: str) -> Any:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if m:
        cleaned = m.group(1).strip()
    return json.loads(cleaned)


async def _call_gemini(parts: list[dict[str, Any]], timeout: float = 45.0) -> str:
    api_key = get_gemini_api_key()
    if not api_key:
        raise RuntimeError("No Gemini API key configured")
    payload = {"contents": [{"role": "user", "parts": parts}]}
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{GEMINI_ENDPOINT}?key={api_key}",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise RuntimeError("Empty Gemini response")
        text_parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in text_parts)


async def generate_exam_with_ai(
    notebook_name: str,
    source_names: list[str],
    past_exam_texts: list[str],
    past_exam_images: list[tuple[bytes, str]],
    num_questions: int,
    difficulty: str,
    exam_format: str,
    question_types: list[str],
    weak_topics: list[str] | None = None,
) -> dict[str, Any]:
    api_key = get_gemini_api_key()
    if not api_key:
        return generate_parametric_exam(
            notebook_name=notebook_name,
            source_names=source_names,
            num_questions=num_questions,
            question_types=question_types,
            exam_format=exam_format,
            weak_topics=weak_topics,
        )

    types_str = ", ".join(question_types or ["calculated", "multichoice", "ordering", "ddmarker", "written"])
    sources_str = ", ".join(source_names) if source_names else "(all notebook sources)"
    weak_str = ", ".join(weak_topics) if weak_topics else "none"
    past_str = "\n\n---\n\n".join(t[:4000] for t in past_exam_texts if t)[:10000]

    system_prompt = f"""Du bist ein deutscher Hochschul-Professor an der Hochschule Düsseldorf (HSD) im Fach "{notebook_name}".
Erstelle eine realistische Klausur im HSD-Moodle-Stil als striktes JSON-Objekt (ohne Markdown-Erklärung drumherum).

Parameter:
- Fach / Notebook: {notebook_name}
- Ausgewählte Themen/Quellen: {sources_str}
- Schwächen-Fokus: {weak_str}
- Schwierigkeitsgrad: {difficulty}
- Format: {exam_format}
- Anzahl Aufgaben: {num_questions}
- Erlaubte Aufgabentypen: {types_str}

WICHTIG: Verwende für alle mathematischen Formeln LaTeX mit $...$ (inline) und $$...$$ (display).
Wenn Altklausuren beigefügt sind, übernimm genau deren Stil, Ton und Aufgabentiefe, aber erstelle FRISCHE Zahlenwerte und neue Varianten.

Jede Aufgabe im Array "questions" MUSS exakt dieses Schema haben:
{{
  "id": "q1",
  "type": "calculated" | "multichoice" | "ordering" | "ddmarker" | "written",
  "title": "Kurzer Aufgabentitel",
  "topic": "Themengebiet",
  "points": 2.0,
  "prompt_md": "Aufgabentext mit LaTeX-Formeln...",
  "hint_1": "Erster kleiner Tipp...",
  "hint_2": "Zweiter konkreterer Tipp (Ansatz/Formel)...",
  "solution_md": "Ausführliche Musterlösung mit LaTeX...",
  "params": {{}},
  "config": {{ ... }}
}}

Je nach "type" muss "config" exakt so aussehen:
1) "calculated":
   {{"expected_value": 12.5, "expected_unit": "mV", "units": [{{"label": "V", "factor": 1000.0}}, {{"label": "mV", "factor": 1.0}}], "tolerance_rel": 0.02}}
   (factor = wie viele Basiseinheiten von expected_unit in dieser Einheit stecken, z. B. 1 V = 1000 mV. Wenn keine Einheitenauswahl nötig ist, units: [] setzen.)
2) "multichoice":
   {{"multi": true, "options": [{{"id": "a", "text": "..."}}, ... bis "f" oder "h"], "correct_ids": ["a", "c"]}}
3) "ordering":
   {{"items": ["Schritt C", "Schritt A", ...], "correct_order": ["Schritt A", "Schritt C", ...]}}
4) "ddmarker":
   {{"plot_type": "bode", "f_g": 100, "f_min": 1.0, "f_max": 10000.0, "markers": [{{"id": "cutoff", "label": "Grenzfrequenz", "target_f": 100, "tol_decades": 0.22}}]}}
5) "written":
   {{"rubric": ["Kriterium 1 (1.5 P)", "Kriterium 2 (1.5 P)"], "allow_photo": true}}

Gib NUR valides JSON mit der Struktur {{"title": "...", "questions": [...]}} zurück."""

    parts: list[dict[str, Any]] = [{"text": system_prompt}]
    if past_str:
        parts.append({"text": f"Auszug aus hochgeladener Altklausur als Stil-Vorlage:\n{past_str}"})
    for img_bytes, mime in past_exam_images[:2]:
        parts.append(
            {
                "inlineData": {
                    "mimeType": mime or "image/png",
                    "data": base64.b64encode(img_bytes).decode("ascii"),
                }
            }
        )

    try:
        raw = await _call_gemini(parts, timeout=60.0)
        parsed = _extract_json(raw)
        questions = parsed.get("questions", [])
        if not isinstance(questions, list) or not questions:
            raise ValueError("No questions returned by Gemini")
        for idx, q in enumerate(questions, start=1):
            q.setdefault("id", f"q{idx}")
            q.setdefault("points", 2.0)
            q.setdefault("topic", notebook_name)
            q.setdefault("hint_1", "Überlegen Sie zuerst, welche Grundformel aus der Formelsammlung passt.")
            q.setdefault("hint_2", "Prüfen Sie alle Einheiten und Vorzeichen vor dem Einsetzen.")
            q.setdefault("params", {})
        return {
            "title": parsed.get("title") or f"KI-Probeklausur – {notebook_name}",
            "generator_source": "gemini",
            "questions": questions[:num_questions],
        }
    except Exception:
        fallback = generate_parametric_exam(
            notebook_name=notebook_name,
            source_names=source_names,
            num_questions=num_questions,
            question_types=question_types,
            exam_format=exam_format,
            weak_topics=weak_topics,
        )
        return fallback


async def grade_written_answer(
    question: dict[str, Any],
    text_answer: str,
    image_bytes: Optional[bytes] = None,
    image_mime: Optional[str] = None,
) -> dict[str, Any]:
    max_pts = float(question.get("points", 2.0))
    if not text_answer.strip() and not image_bytes:
        return {
            "earned": 0.0,
            "possible": max_pts,
            "is_correct": False,
            "feedback": "Keine Antwort eingereicht.",
        }

    api_key = get_gemini_api_key()
    if not api_key:
        # Graceful rubric fallback without API key
        word_count = len(text_answer.split())
        est = round(max_pts * (0.6 if word_count >= 15 or image_bytes else 0.35), 2)
        return {
            "earned": est,
            "possible": max_pts,
            "is_correct": est >= max_pts * 0.5,
            "feedback": (
                "Vorläufige Bewertung (kein Gemini API-Key hinterlegt – bitte mit Musterlösung und Rubrik abgleichen). "
                "Hinterlege in den Einstellungen einen Gemini API-Key für automatische KI-Handschriften-Korrektur."
            ),
        }

    rubric = question.get("config", {}).get("rubric", [])
    prompt = f"""Bewerte die studentische Lösung fair mit Teilpunkten und Folgefehler-Erkennung (auf Deutsch).
Aufgabe ({max_pts} Punkte): {question.get('prompt_md')}
Musterlösung: {question.get('solution_md')}
Bewertungsrubrik: {json.dumps(rubric, ensure_ascii=False)}
Textantwort des Studierenden: {text_answer or '(siehe hochgeladenes Handschrift-Foto)'}

Antworte NUR als valides JSON:
{{
  "earned": <Zahl zwischen 0 und {max_pts}>,
  "feedback": "<Kurzes präzises Feedback: Was ist richtig, ab welcher Zeile/Schritt trat ein Fehler auf, welche Teilpunkte gibt es?>"
}}"""

    parts: list[dict[str, Any]] = [{"text": prompt}]
    if image_bytes:
        parts.append(
            {
                "inlineData": {
                    "mimeType": image_mime or "image/jpeg",
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            }
        )

    try:
        raw = await _call_gemini(parts, timeout=45.0)
        parsed = _extract_json(raw)
        earned = max(0.0, min(max_pts, float(parsed.get("earned", 0.0))))
        return {
            "earned": round(earned, 2),
            "possible": max_pts,
            "is_correct": earned >= max_pts * 0.5,
            "feedback": parsed.get("feedback", "Bewertet."),
        }
    except Exception as exc:
        return {
            "earned": round(max_pts * 0.5, 2),
            "possible": max_pts,
            "is_correct": True,
            "feedback": f"KI-Korrektur fehlgeschlagen ({exc}); bitte manuell mit Musterlösung abgleichen.",
        }


async def tutor_chat(
    notebook_name: str,
    question: dict[str, Any],
    user_answer: Any,
    grading_feedback: str,
    history: list[dict[str, str]],
    user_message: str,
) -> str:
    api_key = get_gemini_api_key()
    if not api_key:
        return (
            "Für den interaktiven **KI-Tutor** wird ein kostenloser Gemini API-Key aus Google AI Studio benötigt "
            "(oben über **Einstellungen / Android** eintragbar).\n\n"
            f"**Bis dahin hilft dir die Musterlösung zu dieser Aufgabe:**\n{question.get('solution_md', '')}"
        )

    conv = "\n".join(f"{m.get('role', 'user')}: {m.get('text', '')}" for m in history[-8:])
    prompt = f"""Du bist ein geduldiger, präziser Hochschul-Tutor für "{notebook_name}".
Erkläre dem Studierenden Schritt für Schritt auf Deutsch (mit LaTeX $...$ / $$...$$), wo sein Fehler lag und wie der Lösungsweg funktioniert.

Aufgabe: {question.get('prompt_md')}
Musterlösung: {question.get('solution_md')}
Antwort des Studierenden: {json.dumps(user_answer, ensure_ascii=False)}
Korrektur-Feedback: {grading_feedback}

Bisheriger Chat:
{conv}

Aktuelle Frage des Studierenden: {user_message}"""

    try:
        return await _call_gemini([{"text": prompt}], timeout=35.0)
    except Exception as exc:
        return f"KI-Tutor konnte gerade nicht antworten: {exc}"
