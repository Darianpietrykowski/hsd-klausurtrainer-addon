---
name: agy-klausur-protocol
description: Process pending Klausurtrainer jobs (exam generation or handwritten solution grading) from the user's Home Assistant GreenBox add-on (2b697794_klausurtrainer) or local Klausurtrainer (localhost:8765) using the active Antigravity model (Hydrogen/Neon). Trigger whenever the user says "AGY Protokoll", "Protokoll auslösen", "Klausurtrainer abarbeiten", or asks to process pending exam/grading jobs.
---

# AGY Protokoll (Klausurtrainer Job-Bridge)

When the user triggers **"AGY Protokoll"**, check for pending jobs on BOTH:
1. **Home Assistant GreenBox Add-on** (`slug: "2b697794_klausurtrainer"`) via MCP tool `homeassistant:ha_manage_app` with `path: "/api/agy/jobs/pending"`, `method: "GET"`.
2. (If running locally) `GET http://127.0.0.1:8765/api/agy/jobs/pending`.

## Processing a `generate_exam` Job
1. Inspect `job.payload` (`notebook_id`, `notebook_name`, `source_names`, `exam_format`, `mode`, `duration_min`, `num_questions`, `difficulty`, `question_types`, `weak_spot`).
2. Generate high-quality HSD-style exam questions in German with LaTeX (`$...$` / `$$...$$`) matching the exact schema:
   - `calculated`: `config: { expected_value, expected_unit, units: [{label, factor}], tolerance_rel: 0.02 }`
   - `multichoice`: `config: { multi: true, options: [{id: "a", text: "..."}], correct_ids: ["a", "c"] }`
   - `ordering`: `config: { items: [...], correct_order: [...] }`
   - `ddmarker`: `config: { plot_type: "bode", f_g: 100, f_min: 1.0, f_max: 10000.0, markers: [{id: "cutoff", label: "Grenzfrequenz", target_f: 100, tol_decades: 0.22}] }`
   - `written`: `config: { rubric: [...], allow_photo: true }`
   - **Technical Diagrams (`diagram_svg`)**: For engineering/control/measurement questions (especially in `written` exams), include an inline `diagram_svg` string (`<svg viewBox="0 0 560 170" ...>...</svg>`) showing the block diagram, circuit schematic, Wheatstone bridge, or Bode/step-response plot with crisp strokes (`#0f172a` / `#0073a5`) and clear labels!
3. POST the result back via `ha_manage_app` (`slug: "2b697794_klausurtrainer"`, `method: "POST"`, `path: "/api/agy/jobs/{job_id}/complete"`, `body: {"exam": {"title": "...", "generator_source": "agy_model", "questions": [...]}, "message": "Erstellt mit AGY"}`).

## Processing a `grade_exam` Job
1. Fetch the full attempt via `ha_manage_app` (`slug: "2b697794_klausurtrainer"`, `method: "GET"`, `path: "/api/exams/{attempt_id}"`).
2. Grade every question carefully with realistic HSD partial credit, first-error identification, and clear German feedback.
3. POST the grading back via `ha_manage_app` (`slug: "2b697794_klausurtrainer"`, `method: "POST"`, `path: "/api/agy/jobs/{job_id}/complete"`, `body: {"grading": {"results": {"q1": {"earned": 2.0, "possible": 2.0, "is_correct": true, "feedback": "..."}}}, "message": "Korrigiert mit AGY"}`).
