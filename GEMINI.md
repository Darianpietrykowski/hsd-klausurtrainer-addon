# Global User Workflows (Always Active)

- When the user writes **"AGY Protokoll"** (or asks to process Klausurtrainer jobs), ALWAYS read and follow `C:\Users\darif\.gemini\config\skills\agy-klausur-protocol\SKILL.md` to fetch pending jobs from the Home Assistant GreenBox add-on `2b697794_klausurtrainer` (`/api/agy/jobs/pending`) via the `homeassistant` MCP server (`ha_manage_app`), complete them with the active model, and POST the result to `/api/agy/jobs/{id}/complete`.
- When the user asks about their **NotebookLM** notebooks or sources (e.g. Regelungstechnik, Messtechnik, BWL, Festigkeitslehre), ALWAYS read and follow `C:\Users\darif\.gemini\config\skills\notebook-api\SKILL.md`.
