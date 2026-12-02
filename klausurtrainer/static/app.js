let state = {
  notebooks: [],
  sources: [],
  presets: [],
  documents: [],
  format: "eklausur",
  mode: "exam",
  currentAttempt: null,
  currentQIdx: 0,
  answers: {},
  flags: new Set(),
  scratchpads: {},
  elapsedSec: 0,
  timerInterval: null,
  timerHidden: false,
  gradeChart: null,
  tutorHistories: {},
  autoSaveTimer: null,
};

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}

document.addEventListener("DOMContentLoaded", async () => {
  await Promise.all([loadInfo(), loadNotebooks(), loadPresets(), loadStats(), loadOpenAttempts()]);
});

async function apiFetch(url, options = {}) {
  const relUrl = url.startsWith("/") ? url.slice(1) : url;
  const res = await fetch(relUrl, options);
  if (!res.ok) {
    let msg = `Fehler ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

function renderMath(el) {
  if (!el || typeof renderMathInElement !== "function") return;
  try {
    renderMathInElement(el, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "$", right: "$", display: false },
      ],
      throwOnError: false,
    });
  } catch {}
}

function getPromptMd(q) {
  return q?.prompt_md || q?.prompt || q?.question || q?.text || "";
}

function getSolutionMd(q) {
  return q?.solution_md || q?.solution || q?.answer || "";
}

function formatMdLite(text) {
  if (!text) return "";
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/\n/g, "<br>");
}

async function loadInfo() {
  try {
    const info = await apiFetch("/api/info");
    document.getElementById("lan-url-display").textContent = info.lan_url;
    const badge = document.getElementById("status-badge");
    if (info.gcloud?.ok) {
      badge.innerHTML = `<span class="dot"></span>${info.gemini_configured ? "Verbunden · KI" : "Verbunden"}`;
      badge.classList.remove("warn");
    } else {
      badge.innerHTML = `<span class="dot"></span>Online`;
      badge.classList.remove("warn");
    }
  } catch {}
}

async function loadNotebooks() {
  const sel = document.getElementById("notebook-select");
  sel.innerHTML = `<option value="">Notebooks werden geladen...</option>`;
  try {
    const data = await apiFetch("/api/notebooks");
    state.notebooks = data.notebooks || [];
    if (!state.notebooks.length) {
      sel.innerHTML = `<option value="">Keine Notebooks gefunden</option>`;
      return;
    }
    sel.innerHTML = state.notebooks
      .map((nb) => `<option value="${nb.id}">${nb.displayName}</option>`)
      .join("");
    await onNotebookChange();
  } catch (err) {
    sel.innerHTML = `<option value="">Fehler: ${err.message}</option>`;
  }
}

async function onNotebookChange() {
  const nbId = document.getElementById("notebook-select").value;
  if (!nbId) return;
  await Promise.all([loadSources(nbId), loadDocuments(nbId), loadStats(nbId)]);
}

async function loadSources(nbId) {
  const box = document.getElementById("sources-list");
  box.innerHTML = `<div class="muted">Quellen werden geladen...</div>`;
  try {
    const data = await apiFetch(`/api/notebooks/${nbId}/sources`);
    state.sources = data.sources || [];
    if (!state.sources.length) {
      box.innerHTML = `<div class="muted">Keine Quellen in diesem Notebook.</div>`;
      return;
    }
    box.innerHTML = state.sources
      .map(
        (s) => `
      <label class="source-item">
        <input type="checkbox" class="source-cb" value="${s.displayName.replace(/"/g, "&quot;")}" checked />
        <span>${s.displayName}</span>
      </label>`
      )
      .join("");
  } catch (err) {
    box.innerHTML = `<div class="muted">Quellen konnten nicht geladen werden: ${err.message}</div>`;
  }
}

function toggleAllSources(checked) {
  document.querySelectorAll(".source-cb").forEach((cb) => (cb.checked = checked));
}

async function loadDocuments(nbId) {
  try {
    const data = await apiFetch(`/api/documents/${nbId}`);
    state.documents = data.documents || [];
    const formulas = state.documents.filter((d) => d.doc_type === "formula_sheet");
    const pasts = state.documents.filter((d) => d.doc_type === "past_exam");
    document.getElementById("formula-doc-list").innerHTML = formulas.length
      ? formulas.map((f) => `✓ ${f.filename}`).join("<br>")
      : "Keine eigene hochgeladen (integrierte Kurzformeln aktiv)";
    document.getElementById("past-doc-list").innerHTML = pasts.length
      ? pasts.map((p) => `✓ ${p.filename}`).join("<br>")
      : "Optional: Altklausur als Stil-Vorlage hochladen";
  } catch {}
}

async function uploadDoc(docType, input) {
  const file = input.files?.[0];
  const nbId = document.getElementById("notebook-select").value;
  if (!file || !nbId) return;
  const fd = new FormData();
  fd.append("notebook_id", nbId);
  fd.append("doc_type", docType);
  fd.append("file", file);
  try {
    await apiFetch("/api/documents/upload", { method: "POST", body: fd });
    input.value = "";
    await loadDocuments(nbId);
  } catch (err) {
    alert("Upload fehlgeschlagen: " + err.message);
  }
}

function setSeg(kind, val, btn) {
  state[kind] = val;
  btn.parentElement.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  if (kind === "mode" && val === "single") {
    document.getElementById("num-questions").value = "1";
    document.getElementById("duration-select").value = "0";
  } else if (kind === "mode" && val !== "single") {
    const nEl = document.getElementById("num-questions");
    if (nEl.value === "1") nEl.value = "6";
    const dEl = document.getElementById("duration-select");
    if (dEl.value === "0") dEl.value = "45";
  }
}

function getCurrentConfig() {
  const sel = document.getElementById("notebook-select");
  const nbId = sel.value;
  const nbName = sel.options[sel.selectedIndex]?.textContent || "";
  const sourceNames = Array.from(document.querySelectorAll(".source-cb:checked")).map((c) => c.value);
  const qTypes = Array.from(document.querySelectorAll(".qtype-cb:checked")).map((c) => c.value);
  return {
    notebook_id: nbId,
    notebook_name: nbName,
    source_names: sourceNames,
    exam_format: state.format,
    mode: state.mode,
    duration_min: parseInt(document.getElementById("duration-select").value, 10),
    num_questions: parseInt(document.getElementById("num-questions").value, 10) || 6,
    difficulty: document.getElementById("difficulty-select").value,
    question_types: qTypes.length ? qTypes : ["calculated", "multichoice", "ordering", "ddmarker"],
  };
}

/* Presets */
async function loadPresets() {
  try {
    const data = await apiFetch("/api/presets");
    state.presets = data.presets || [];
    const sel = document.getElementById("preset-select");
    sel.innerHTML =
      `<option value="">-- Preset wählen --</option>` +
      state.presets.map((p) => `<option value="${p.id}">${p.name} (${p.notebook_name})</option>`).join("");
  } catch {}
}

async function saveCurrentPreset() {
  const cfg = getCurrentConfig();
  if (!cfg.notebook_id) return alert("Bitte zuerst ein Fach auswählen.");
  const name = prompt("Name für das Preset:", `${cfg.notebook_name} (${cfg.duration_min} Min.)`);
  if (!name) return;
  await apiFetch("/api/presets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      notebook_id: cfg.notebook_id,
      notebook_name: cfg.notebook_name,
      config: cfg,
    }),
  });
  await loadPresets();
}

async function applySelectedPreset() {
  const id = parseInt(document.getElementById("preset-select").value, 10);
  const p = state.presets.find((x) => x.id === id);
  if (!p) return;
  const c = p.config;
  document.getElementById("notebook-select").value = c.notebook_id;
  await onNotebookChange();
  document.getElementById("duration-select").value = String(c.duration_min);
  document.getElementById("num-questions").value = String(c.num_questions);
  document.getElementById("difficulty-select").value = c.difficulty;
  document.querySelectorAll("#format-seg .seg-btn").forEach((b) => {
    const active = b.dataset.val === c.exam_format;
    b.classList.toggle("active", active);
  });
  state.format = c.exam_format;
  document.querySelectorAll("#mode-seg .seg-btn").forEach((b) => {
    const active = b.dataset.val === c.mode;
    b.classList.toggle("active", active);
  });
  state.mode = c.mode;
  document.querySelectorAll(".qtype-cb").forEach((cb) => {
    cb.checked = (c.question_types || []).includes(cb.value);
  });
}

async function deleteSelectedPreset() {
  const id = parseInt(document.getElementById("preset-select").value, 10);
  if (!id) return;
  await apiFetch(`/api/presets/${id}`, { method: "DELETE" });
  await loadPresets();
}

/* Stats & Chart */
async function loadStats(nbId = "") {
  try {
    const url = nbId ? `/api/stats?notebook_id=${encodeURIComponent(nbId)}` : "/api/stats";
    const data = await apiFetch(url);
    renderGradeChart(data.history || []);
    renderHistoryList(data.history || []);
    renderWeakTopics(data.weak_topics || []);
  } catch {}
}

function renderGradeChart(history) {
  const ctx = document.getElementById("grade-chart");
  if (!ctx || typeof Chart === "undefined") return;
  if (state.gradeChart) state.gradeChart.destroy();
  const labels = history.map((h, i) => `#${i + 1}`);
  const grades = history.map((h) => h.grade);
  state.gradeChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: labels.length ? labels : ["Start"],
      datasets: [
        {
          label: "Note",
          data: grades.length ? grades : [null],
          borderColor: "#4f46e5",
          backgroundColor: "rgba(79,70,229,0.08)",
          borderWidth: 2,
          pointRadius: 3,
          tension: 0.3,
          fill: true,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: { min: 1.0, max: 5.0, reverse: true, grid: { color: "#ecece8" } },
      },
    },
  });
}

function renderHistoryList(history) {
  const box = document.getElementById("history-list");
  if (!history.length) {
    box.innerHTML = `<div class="muted">Noch keine abgeschlossenen Klausuren.</div>`;
    return;
  }
  box.innerHTML = history
    .slice(-5)
    .reverse()
    .map(
      (h) => `
      <div class="stat-row clickable" onclick="openAttemptResult(${h.id})">
        <div><strong>${h.title}</strong><br><span class="muted">${h.score} / ${h.max_score} Pkt. (${h.pct}%)</span></div>
        <strong>Note ${String(h.grade).replace(".", ",")}</strong>
      </div>`
    )
    .join("");
}

function renderWeakTopics(topics) {
  const box = document.getElementById("weak-topics-list");
  if (!topics.length) {
    box.innerHTML = `<div class="muted">Schließe deine erste Probeklausur ab, um Schwachstellen zu sehen.</div>`;
    return;
  }
  box.innerHTML = topics
    .map(
      (t) => `
      <div class="stat-row">
        <span>${t.topic}</span>
        <strong style="color:${t.accuracy < 60 ? "#d93025" : "#137333"}">${t.accuracy}%</strong>
      </div>`
    )
    .join("");
}

/* Navigation & Open Attempts (Fortführen) */
async function loadOpenAttempts() {
  const card = document.getElementById("open-attempts-card");
  const list = document.getElementById("open-attempts-list");
  try {
    const data = await apiFetch("/api/exams/open");
    const items = data.attempts || [];
    if (!items.length) {
      card.classList.add("hidden");
      return;
    }
    card.classList.remove("hidden");
    list.innerHTML = items
      .map((a) => {
        const pct = a.total_questions ? Math.round((a.answered_questions / a.total_questions) * 100) : 0;
        const minsDone = Math.floor((a.elapsed_sec || 0) / 60);
        const fmtLabel = a.exam_format === "written" ? "Klassisch Schriftlich" : "E-Klausur";
        return `
        <div class="resume-item">
          <div class="resume-meta">
            <span>${a.notebook_name} · ${fmtLabel}</span>
            <span>${minsDone} Min. aktiv</span>
          </div>
          <div class="resume-title">${a.title}</div>
          <div>
            <div class="muted" style="font-size:12px;margin-bottom:4px;">${a.answered_questions} / ${a.total_questions} Aufgaben beantwortet (${a.max_score} Pkt.)</div>
            <div class="resume-progress-bar"><div class="resume-progress-fill" style="width:${pct}%"></div></div>
          </div>
          <div class="resume-actions">
            <button class="btn-primary" style="padding:6px 13px;font-size:12.5px;" onclick="resumeAttempt(${a.id})">Fortführen</button>
            <button class="btn-icon-danger" onclick="deleteOpenAttempt(${a.id})" title="Verwerfen">✕</button>
          </div>
        </div>`;
      })
      .join("");
  } catch {
    card.classList.add("hidden");
  }
}

async function resumeAttempt(attemptId) {
  try {
    const data = await apiFetch(`/api/exams/${attemptId}`);
    loadAttemptIntoExam(data.attempt);
  } catch (err) {
    alert("Klausur konnte nicht geladen werden: " + err.message);
  }
}

async function deleteOpenAttempt(attemptId) {
  if (!confirm("Laufende Klausur wirklich verwerfen?")) return;
  await apiFetch(`/api/exams/${attemptId}`, { method: "DELETE" });
  await loadOpenAttempts();
}

function setActiveView(viewId) {
  ["view-dashboard", "view-exam", "view-written-exam", "view-single-learn", "view-result"].forEach((id) => {
    document.getElementById(id).classList.toggle("hidden", id !== viewId);
  });
  document.getElementById("nav-dashboard").classList.toggle("active", viewId === "view-dashboard");
  document
    .getElementById("nav-exam")
    .classList.toggle("active", viewId === "view-exam" || viewId === "view-written-exam" || viewId === "view-single-learn");
  document.getElementById("nav-result").classList.toggle("active", viewId === "view-result");
}

function showDashboard() {
  if (state.currentAttempt && !state.currentAttempt.completed_at) {
    autoSave();
  }
  stopTimer();
  setActiveView("view-dashboard");
  loadStats(document.getElementById("notebook-select").value);
  loadOpenAttempts();
}

function showActiveExamView() {
  if (!state.currentAttempt) return showDashboard();
  if (state.currentAttempt.mode === "single") {
    setActiveView("view-single-learn");
  } else {
    setActiveView(state.currentAttempt.exam_format === "written" ? "view-written-exam" : "view-exam");
  }
}

function showResultView() {
  setActiveView("view-result");
}

/* Start Exam */
async function startExam(weakSpot = false) {
  const cfg = getCurrentConfig();
  if (!cfg.notebook_id) return alert("Bitte zuerst ein NotebookLM-Fach auswählen.");
  const btn = weakSpot ? document.getElementById("btn-weak-booster") : document.getElementById("btn-start-exam");
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Klausur wird erstellt...";
  try {
    const payload = { ...cfg, weak_spot: weakSpot };
    if (weakSpot) {
      payload.num_questions = Math.min(5, cfg.num_questions);
    }
    const data = await apiFetch("/api/exams/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    loadAttemptIntoExam(data.attempt);
  } catch (err) {
    alert("Fehler beim Erstellen der Klausur: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}

async function retrySameConfig() {
  if (!state.currentAttempt) return showDashboard();
  const cfg = state.currentAttempt.config;
  const data = await apiFetch("/api/exams/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cfg),
  });
  loadAttemptIntoExam(data.attempt);
}

function loadAttemptIntoExam(att) {
  state.currentAttempt = att;
  state.currentQIdx = 0;
  state.answers = att.answers?.answers || {};
  state.flags = new Set(att.answers?.flags || []);
  state.scratchpads = att.answers?.scratchpads || {};
  state.elapsedSec = att.elapsed_sec || 0;

  document.getElementById("nav-exam").classList.remove("hidden");
  const genSrc =
    att.exam?.generator_source === "agy_model"
      ? "AGY (Hydrogen/Neon)"
      : att.exam?.generator_source === "gemini"
      ? "KI-generiert"
      : "Parametrischer HSD-Pool";

  populateFormulaDrawer();

  if (att.mode === "single") {
    setActiveView("view-single-learn");
    stopTimer();
    renderSingleLearnView(att);
  } else if (att.exam_format === "written") {
    document.getElementById("written-source-badge").textContent = genSrc;
    setActiveView("view-written-exam");
    startTimer();
    renderWrittenPaperView(att);
  } else {
    document.getElementById("exam-breadcrumb").textContent = `${att.notebook_name} / E-Klausur`;
    document.getElementById("exam-title").textContent = att.title;
    document.getElementById("exam-source-badge").textContent = genSrc;
    setActiveView("view-exam");
    startTimer();
    renderCurrentQuestion();
    renderTestNav();
  }
}

function startTimer() {
  stopTimer();
  const dur = state.currentAttempt?.duration_sec || 0;
  const wrap = document.getElementById("timer-wrap");
  const wWrap = document.getElementById("written-timer-wrap");
  if (!dur) {
    wrap.classList.add("hidden");
    if (wWrap) wWrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");
  if (wWrap) wWrap.classList.remove("hidden");
  updateTimerDisplay();
  state.timerInterval = setInterval(() => {
    state.elapsedSec += 1;
    updateTimerDisplay();
    if (state.elapsedSec % 10 === 0) autoSave();
    if (dur - state.elapsedSec <= 0) {
      stopTimer();
      alert("Die Zeit ist abgelaufen – dein Versuch wird jetzt ausgewertet.");
      submitExam();
    }
  }, 1000);
}

function stopTimer() {
  if (state.timerInterval) {
    clearInterval(state.timerInterval);
    state.timerInterval = null;
  }
}

function updateTimerDisplay() {
  const dur = state.currentAttempt?.duration_sec || 0;
  const rem = Math.max(0, dur - state.elapsedSec);
  const h = Math.floor(rem / 3600);
  const m = Math.floor((rem % 3600) / 60);
  const s = rem % 60;
  const text = `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  const el = document.getElementById("timer-display");
  if (el) el.textContent = text;
  const wEl = document.getElementById("written-timer-display");
  if (wEl) wEl.textContent = text;
}

function toggleTimerVisibility() {
  state.timerHidden = !state.timerHidden;
  document.getElementById("timer-box").classList.toggle("hidden", state.timerHidden);
  document.getElementById("timer-hide-btn").textContent = state.timerHidden ? "Anzeigen" : "Verbergen";
}

function isQuestionAnswered(qid) {
  const a = state.answers[qid];
  if (!a) return false;
  if (Array.isArray(a)) return a.length > 0;
  if (typeof a === "object") {
    return Boolean((a.value && String(a.value).trim()) || a.f !== undefined || (a.text && a.text.trim()) || a.image_url);
  }
  return Boolean(String(a).trim());
}

function renderTestNav() {
  const qs = state.currentAttempt?.exam?.questions || [];
  const grid = document.getElementById("test-nav-grid");
  grid.innerHTML = qs
    .map((q, idx) => {
      const cls = [
        "qn-tile",
        idx === state.currentQIdx ? "current" : "",
        isQuestionAnswered(q.id) ? "answered" : "",
        state.flags.has(q.id) ? "flagged" : "",
      ]
        .filter(Boolean)
        .join(" ");
      return `<button type="button" class="${cls}" onclick="jumpToQuestion(${idx})"><span>${idx + 1}</span><span class="qn-bar"></span></button>`;
    })
    .join("");
}

function jumpToQuestion(idx) {
  autoSave();
  state.currentQIdx = idx;
  renderCurrentQuestion();
  renderTestNav();
}

function prevQuestion() {
  if (state.currentQIdx > 0) jumpToQuestion(state.currentQIdx - 1);
}

function nextOrFinish() {
  const qs = state.currentAttempt?.exam?.questions || [];
  if (state.currentQIdx < qs.length - 1) {
    jumpToQuestion(state.currentQIdx + 1);
  } else {
    confirmSubmitExam();
  }
}

function toggleFlagCurrent() {
  const q = state.currentAttempt.exam.questions[state.currentQIdx];
  if (state.flags.has(q.id)) state.flags.delete(q.id);
  else state.flags.add(q.id);
  renderCurrentQuestion();
  renderTestNav();
  autoSave();
}

function toggleScratchpad() {
  document.getElementById("scratchpad-body").classList.toggle("hidden");
}

function onScratchpadInput() {
  const q = state.currentAttempt.exam.questions[state.currentQIdx];
  state.scratchpads[q.id] = document.getElementById("scratchpad-textarea").value;
}

function revealHint(num) {
  const q = state.currentAttempt.exam.questions[state.currentQIdx];
  const el = document.getElementById(`hint-${num}-text`);
  el.innerHTML = formatMdLite(num === 1 ? q.hint_1 : q.hint_2);
  el.classList.remove("hidden");
  renderMath(el);
}

function renderCurrentQuestion() {
  const qs = state.currentAttempt.exam.questions;
  const q = qs[state.currentQIdx];

  document.getElementById("q-info-num").textContent = `Frage ${state.currentQIdx + 1}`;
  document.getElementById("q-info-status").textContent = isQuestionAnswered(q.id)
    ? "Antwort gespeichert"
    : "Bisher nicht beantwortet";
  document.getElementById("q-info-points").textContent = `Erreichbare Punkte: ${Number(q.points).toFixed(2).replace(".", ",")}`;
  const flagBtn = document.getElementById("q-flag-btn");
  const isFlagged = state.flags.has(q.id);
  flagBtn.classList.toggle("flagged", isFlagged);
  flagBtn.textContent = isFlagged ? "⚑ Markierung entfernen" : "⚑ Frage markieren";

  document.getElementById("q-title-label").textContent = `${q.topic || ""} · ${q.title || ""}`;
  const promptEl = document.getElementById("q-prompt");
  promptEl.innerHTML = formatMdLite(getPromptMd(q));
  renderMath(promptEl);

  // Diagram / Figure
  const diagBox = document.getElementById("q-diagram-box");
  const diagHtml = getDiagramHtml(q);
  if (diagHtml) {
    diagBox.innerHTML = diagHtml;
    diagBox.classList.remove("hidden");
  } else {
    diagBox.innerHTML = "";
    diagBox.classList.add("hidden");
  }

  // Hints
  const hintsBox = document.getElementById("q-hints-box");
  const isTraining = state.currentAttempt.mode === "training";
  hintsBox.classList.toggle("hidden", !isTraining);
  document.getElementById("hint-1-text").classList.add("hidden");
  document.getElementById("hint-2-text").classList.add("hidden");

  // Scratchpad
  document.getElementById("scratchpad-textarea").value = state.scratchpads[q.id] || "";

  // Prev / Next buttons
  document.getElementById("btn-prev-q").style.visibility = state.currentQIdx === 0 ? "hidden" : "visible";
  document.getElementById("btn-next-q").textContent =
    state.currentQIdx === qs.length - 1 ? "Versuch abschließen ..." : "Nächste Seite";

  renderQuestionWidget(q);
}

function renderQuestionWidget(q) {
  const box = document.getElementById("q-widget");
  const ans = state.answers[q.id];

  if (q.type === "calculated") {
    const val = ans?.value ?? "";
    const unit = ans?.unit ?? "";
    const units = q.config?.units || [];
    const unitSelect = units.length
      ? `<select id="calc-unit-sel" class="calc-unit" onchange="onCalcChange('${q.id}')">
          <option value="">Auswählen ...</option>
          ${units.map((u) => `<option value="${u.label}" ${unit === u.label ? "selected" : ""}>${u.label}</option>`).join("")}
        </select>`
      : `<span class="muted">${q.config?.expected_unit || ""}</span>`;
    box.innerHTML = `
      <div class="calc-row">
        <label for="calc-val-inp"><strong>Antwort:</strong></label>
        <input id="calc-val-inp" type="text" inputmode="decimal" class="calc-input" value="${String(val).replace(/"/g, "&quot;")}" oninput="onCalcChange('${q.id}')" placeholder="Zahlenwert" />
        ${unitSelect}
      </div>`;
  } else if (q.type === "multichoice") {
    const selected = new Set(Array.isArray(ans) ? ans : []);
    const opts = q.config?.options || [];
    box.innerHTML = `<div class="mc-list">${opts
      .map(
        (o) => `
      <label class="mc-option">
        <input type="checkbox" value="${o.id}" ${selected.has(o.id) ? "checked" : ""} onchange="onMcChange('${q.id}')" />
        <span><strong>${o.id}.</strong> ${formatMdLite(o.text)}</span>
      </label>`
      )
      .join("")}</div>`;
    renderMath(box);
  } else if (q.type === "ordering") {
    const items = Array.isArray(ans) && ans.length ? ans : [...(q.config?.items || [])];
    state.answers[q.id] = items;
    box.innerHTML = `<div class="order-container" id="order-list">${items
      .map(
        (item, i) => `
      <div class="order-card" draggable="true" data-idx="${i}" ondragstart="onOrderDragStart(event, ${i})" ondragover="event.preventDefault()" ondrop="onOrderDrop(event, '${q.id}', ${i})">
        <div class="order-left">
          <span class="drag-grip">⋮⋮</span>
          <span>${formatMdLite(item)}</span>
        </div>
        <div class="order-btns">
          <button type="button" onclick="moveOrderItem('${q.id}', ${i}, -1)" ${i === 0 ? "disabled" : ""}>↑</button>
          <button type="button" onclick="moveOrderItem('${q.id}', ${i}, 1)" ${i === items.length - 1 ? "disabled" : ""}>↓</button>
        </div>
      </div>`
      )
      .join("")}</div>`;
  } else if (q.type === "ddmarker") {
    const fVal = ans?.f ? `${Number(ans.f).toFixed(1)} Hz` : "Noch nicht gesetzt";
    box.innerHTML = `
      <div class="bode-wrap">
        <canvas id="bode-canvas" width="640" height="320" class="bode-canvas"></canvas>
        <div class="bode-chip-bar">
          <span class="marker-chip">⌖ Grenzfrequenz</span>
          <span class="muted">Klicke oder ziehe auf das Bode-Diagramm: <strong id="bode-readout">${fVal}</strong></span>
        </div>
      </div>`;
    initBodeCanvas(q);
  } else {
    const txt = ans?.text ?? "";
    const imgUrl = (ans?.image_url ?? "").replace(/^\//, "");
    box.innerHTML = `
      <textarea id="written-inp" class="written-textarea" placeholder="Schreibe hier deinen Rechenweg / deine Antwort – oder fotografiere deine Rechnung..." oninput="onWrittenChange('${q.id}')">${txt}</textarea>
      <div class="photo-upload-row">
        <label class="btn-secondary-sm" style="cursor:pointer;">
          📷 Handschrift-Foto aufnehmen / hochladen
          <input type="file" accept="image/*" capture="environment" class="hidden" onchange="uploadHandwriting('${q.id}', this)" />
        </label>
        <span class="muted" id="hw-status">${imgUrl ? "Foto gespeichert ✓" : "Optional (für KI-Korrektur)"}</span>
      </div>
      ${imgUrl ? `<img src="${imgUrl}" class="photo-preview" alt="Handschrift" />` : ""}`;
  }
}

function onCalcChange(qid) {
  const val = document.getElementById("calc-val-inp")?.value || "";
  const unitEl = document.getElementById("calc-unit-sel");
  const unit = unitEl ? unitEl.value : "";
  state.answers[qid] = { value: val, unit };
  renderTestNav();
  scheduleAutoSave();
}

function onMcChange(qid) {
  const checked = Array.from(document.querySelectorAll("#q-widget input[type=checkbox]:checked")).map((c) => c.value);
  state.answers[qid] = checked;
  renderTestNav();
  scheduleAutoSave();
}

let dragSrcIdx = null;
function onOrderDragStart(e, idx) {
  dragSrcIdx = idx;
}
function onOrderDrop(e, qid, targetIdx) {
  e.preventDefault();
  if (dragSrcIdx === null || dragSrcIdx === targetIdx) return;
  const arr = [...state.answers[qid]];
  const [moved] = arr.splice(dragSrcIdx, 1);
  arr.splice(targetIdx, 0, moved);
  state.answers[qid] = arr;
  dragSrcIdx = null;
  renderQuestionWidget(state.currentAttempt.exam.questions[state.currentQIdx]);
  renderTestNav();
}
function moveOrderItem(qid, idx, delta) {
  const arr = [...state.answers[qid]];
  const nIdx = idx + delta;
  if (nIdx < 0 || nIdx >= arr.length) return;
  [arr[idx], arr[nIdx]] = [arr[nIdx], arr[idx]];
  state.answers[qid] = arr;
  renderQuestionWidget(state.currentAttempt.exam.questions[state.currentQIdx]);
  renderTestNav();
}

function onWrittenChange(qid, inputId = "written-inp") {
  const prev = typeof state.answers[qid] === "object" ? state.answers[qid] : {};
  const el = document.getElementById(inputId);
  if (el) {
    state.answers[qid] = { ...prev, text: el.value };
  }
  renderTestNav();
  scheduleAutoSave();
}

async function uploadHandwriting(qid, input, statusId = "hw-status") {
  const file = input.files?.[0];
  if (!file || !state.currentAttempt) return;
  const fd = new FormData();
  fd.append("file", file);
  const stEl = document.getElementById(statusId);
  if (stEl) stEl.textContent = "Wird hochgeladen...";
  try {
    const res = await apiFetch(`/api/exams/${state.currentAttempt.id}/upload-handwriting/${qid}`, {
      method: "POST",
      body: fd,
    });
    const prev = typeof state.answers[qid] === "object" ? state.answers[qid] : {};
    state.answers[qid] = { ...prev, image_url: res.image_url };
    if (state.currentAttempt.exam_format === "written") {
      renderWrittenPaperView(state.currentAttempt);
    } else {
      renderQuestionWidget(state.currentAttempt.exam.questions[state.currentQIdx]);
      renderTestNav();
    }
  } catch (err) {
    alert("Foto-Upload fehlgeschlagen: " + err.message);
  }
}

/* Interactive Bode Plot Canvas (ddmarker) */
function initBodeCanvas(q, canvasId = "bode-canvas", readoutId = "bode-readout") {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const fMin = q.config?.f_min || 1.0;
  const fMax = q.config?.f_max || 10000.0;
  const fG = q.config?.f_g || 100.0;
  const padL = 56, padR = 20, padT = 18, padB = 28;
  const plotW = canvas.width - padL - padR;

  function fToX(f) {
    const ratio = (Math.log10(f) - Math.log10(fMin)) / (Math.log10(fMax) - Math.log10(fMin));
    return padL + ratio * plotW;
  }
  function xToF(x) {
    const ratio = Math.max(0, Math.min(1, (x - padL) / plotW));
    const logF = Math.log10(fMin) + ratio * (Math.log10(fMax) - Math.log10(fMin));
    return Math.pow(10, logF);
  }

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const magTop = padT, magH = 120;
    const phTop = padT + magH + 26, phH = 115;

    // Grid decades
    ctx.strokeStyle = "#e2e8f0";
    ctx.lineWidth = 1;
    ctx.font = "11px sans-serif";
    ctx.fillStyle = "#475569";
    for (let dec = 0; dec <= 4; dec++) {
      const f = Math.pow(10, dec);
      const x = fToX(f);
      ctx.beginPath();
      ctx.moveTo(x, magTop);
      ctx.lineTo(x, phTop + phH);
      ctx.stroke();
      ctx.fillText(`${f}`, x - 10, phTop + phH + 16);
    }
    ctx.fillText("Frequenz f [Hz]", padL + plotW / 2 - 40, canvas.height - 3);

    // Borders
    ctx.strokeStyle = "#94a3b8";
    ctx.strokeRect(padL, magTop, plotW, magH);
    ctx.strokeRect(padL, phTop, plotW, phH);

    // Labels
    ctx.fillText("Magnitude (dB)", 6, magTop + 14);
    ctx.fillText("0 dB", 18, magTop + 20);
    ctx.fillText("-20", 22, magTop + 66);
    ctx.fillText("-40", 22, magTop + 112);

    ctx.fillText("Phase (deg)", 8, phTop + 14);
    ctx.fillText("0°", 26, phTop + 16);
    ctx.fillText("-45°", 20, phTop + phH / 2 + 4);
    ctx.fillText("-90°", 20, phTop + phH - 4);

    // Magnitude curve: -10*log10(1 + (f/fG)^2)
    ctx.strokeStyle = "#0073a5";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    for (let px = 0; px <= plotW; px += 2) {
      const f = xToF(padL + px);
      const db = -10 * Math.log10(1 + Math.pow(f / fG, 2));
      const y = magTop + 16 + (-db / 44) * (magH - 22);
      if (px === 0) ctx.moveTo(padL + px, y);
      else ctx.lineTo(padL + px, Math.min(magTop + magH, y));
    }
    ctx.stroke();

    // Phase curve: -atan(f/fG) * 180/pi
    ctx.strokeStyle = "#0f766e";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    for (let px = 0; px <= plotW; px += 2) {
      const f = xToF(padL + px);
      const deg = -(Math.atan(f / fG) * 180) / Math.PI;
      const y = phTop + 12 + (-deg / 90) * (phH - 20);
      if (px === 0) ctx.moveTo(padL + px, y);
      else ctx.lineTo(padL + px, y);
    }
    ctx.stroke();

    // Draw user marker if placed
    const placed = state.answers[q.id];
    if (placed?.f) {
      const mx = fToX(placed.f);
      ctx.strokeStyle = "#d93025";
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(mx, magTop);
      ctx.lineTo(mx, phTop + phH);
      ctx.stroke();
      ctx.setLineDash([]);

      const db = -10 * Math.log10(1 + Math.pow(placed.f / fG, 2));
      const my = Math.min(magTop + magH, magTop + 16 + (-db / 44) * (magH - 22));
      ctx.fillStyle = "#d93025";
      ctx.beginPath();
      ctx.arc(mx, my, 6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function pickAt(clientX) {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const x = (clientX - rect.left) * scaleX;
    const f = xToF(x);
    state.answers[q.id] = { f };
    const ro = document.getElementById(readoutId);
    if (ro) ro.textContent = `${f.toFixed(1)} Hz`;
    draw();
    renderTestNav();
    scheduleAutoSave();
  }

  let dragging = false;
  canvas.addEventListener("pointerdown", (e) => {
    dragging = true;
    pickAt(e.clientX);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (dragging) pickAt(e.clientX);
  });
  window.addEventListener("pointerup", () => (dragging = false));

  draw();
}

function scheduleAutoSave() {
  if (state.autoSaveTimer) clearTimeout(state.autoSaveTimer);
  state.autoSaveTimer = setTimeout(() => autoSave(), 1200);
}

async function autoSave() {
  if (!state.currentAttempt) return;
  try {
    await apiFetch(`/api/exams/${state.currentAttempt.id}/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        answers: state.answers,
        flags: Array.from(state.flags),
        scratchpads: state.scratchpads,
        elapsed_sec: state.elapsedSec,
      }),
    });
  } catch {}
}

function confirmSubmitExam() {
  if (confirm("Möchtest du diesen Klausurversuch jetzt abschließen und auswerten?")) {
    submitExam();
  }
}

async function submitExam() {
  stopTimer();
  const att = state.currentAttempt;
  try {
    const data = await apiFetch(`/api/exams/${att.id}/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        answers: state.answers,
        flags: Array.from(state.flags),
        scratchpads: state.scratchpads,
        elapsed_sec: state.elapsedSec,
      }),
    });
    renderResultView(data.attempt);
  } catch (err) {
    alert("Fehler bei der Auswertung: " + err.message);
  }
}

async function openAttemptResult(attemptId) {
  const data = await apiFetch(`/api/exams/${attemptId}`);
  renderResultView(data.attempt);
}

function renderResultView(att) {
  state.currentAttempt = att;
  document.getElementById("nav-result").classList.remove("hidden");
  showResultView();

  const pct = att.max_score ? ((att.score / att.max_score) * 100).toFixed(1) : "0.0";
  document.getElementById("res-title").textContent = att.title;
  document.getElementById("res-subtitle").textContent = `${att.notebook_name} · ${att.exam_format === "written" ? "Schriftliche Klausur" : "E-Klausur"}`;
  document.getElementById("res-grade").textContent = String(att.grade).replace(".", ",");
  document.getElementById("res-score").textContent = `${att.score} / ${att.max_score} Pkt. (${pct}%)`;

  const results = att.grading?.results || {};
  const answers = att.answers?.answers || {};
  const list = document.getElementById("res-questions-list");

  list.innerHTML = att.exam.questions
    .map((q, idx) => {
      const r = results[q.id] || { earned: 0, possible: q.points, is_correct: false, feedback: "" };
      const cls = r.is_correct ? "ok" : r.earned > 0 ? "partial" : "wrong";
      const userAns = answers[q.id];
      let userText = "—";
      if (q.type === "calculated" && userAns) userText = `${userAns.value || ""} ${userAns.unit || ""}`;
      else if (q.type === "multichoice" && Array.isArray(userAns)) userText = userAns.join(", ") || "—";
      else if (q.type === "ordering" && Array.isArray(userAns)) userText = userAns.join(" → ");
      else if (q.type === "ddmarker" && userAns?.f) userText = `${Number(userAns.f).toFixed(1)} Hz`;
      else if (q.type === "written" && userAns) userText = userAns.text || (userAns.image_url ? "[Foto eingereicht]" : "—");

      return `
      <div class="res-q-card ${cls}">
        <div class="row-between">
          <strong>Frage ${idx + 1}: ${q.title}</strong>
          <strong>${r.earned} / ${r.possible} Pkt.</strong>
        </div>
        <div style="margin:8px 0;">${formatMdLite(getPromptMd(q))}</div>
        <div class="muted"><strong>Deine Antwort:</strong> ${userText}</div>
        <div style="margin-top:6px;"><strong>Bewertung:</strong> ${r.feedback}</div>
        <div style="margin-top:8px;background:#f8fafc;padding:10px;border-radius:5px;">
          <strong>Musterlösung:</strong><br>${formatMdLite(getSolutionMd(q))}
        </div>
        <div class="tutor-box">
          <button class="btn-secondary-sm" onclick="toggleTutor('${q.id}')">🎓 Erklär mir meinen Fehler (KI-Tutor)</button>
          <div id="tutor-panel-${q.id}" class="hidden" style="margin-top:10px;">
            <div id="tutor-msgs-${q.id}" class="tutor-messages"></div>
            <div class="row-gap">
              <input id="tutor-inp-${q.id}" type="text" class="input-ctrl" placeholder="Rückfrage an den KI-Tutor stellen..." />
              <button class="btn-moodle-primary" onclick="sendTutorMsg('${q.id}')">Senden</button>
            </div>
          </div>
        </div>
      </div>`;
    })
    .join("");

  renderMath(list);
}

async function toggleTutor(qid) {
  const panel = document.getElementById(`tutor-panel-${qid}`);
  const wasHidden = panel.classList.contains("hidden");
  panel.classList.toggle("hidden");
  if (wasHidden && !state.tutorHistories[qid]) {
    state.tutorHistories[qid] = [];
    await askTutor(qid, "Erkläre mir Schritt für Schritt meinen Fehler und den richtigen Lösungsweg.");
  }
}

async function sendTutorMsg(qid) {
  const inp = document.getElementById(`tutor-inp-${qid}`);
  const msg = inp.value.trim();
  if (!msg) return;
  inp.value = "";
  await askTutor(qid, msg);
}

async function askTutor(qid, msg) {
  const hist = state.tutorHistories[qid] || [];
  hist.push({ role: "user", text: msg });
  renderTutorMsgs(qid, hist);
  try {
    const res = await apiFetch("/api/tutor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        attempt_id: state.currentAttempt.id,
        question_id: qid,
        history: hist,
        message: msg,
      }),
    });
    hist.push({ role: "assistant", text: res.reply });
    state.tutorHistories[qid] = hist;
    renderTutorMsgs(qid, hist);
  } catch (err) {
    hist.push({ role: "assistant", text: "Fehler: " + err.message });
    renderTutorMsgs(qid, hist);
  }
}

function renderTutorMsgs(qid, hist) {
  const box = document.getElementById(`tutor-msgs-${qid}`);
  box.innerHTML = hist
    .map((m) => `<div class="tutor-msg ${m.role}">${formatMdLite(m.text)}</div>`)
    .join("");
  renderMath(box);
  box.scrollTop = box.scrollHeight;
}

/* =========================================================
   DIAGRAMS & CLASSICAL DIN-A4 WRITTEN EXAM VIEW
   ========================================================= */
function getDiagramHtml(q) {
  if (q.diagram_svg) {
    return `${q.diagram_svg}${q.diagram_caption ? `<div class="diagram-caption">${q.diagram_caption}</div>` : ""}`;
  }
  const mid = `arr-fb-${String(q.id || "q").replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const txt = `${q.title || ""} ${getPromptMd(q)} ${q.topic || ""}`.toLowerCase();
  if (txt.includes("regelkreis") || txt.includes("führungsübertragungsfunktion") || txt.includes("pol-nullstellen")) {
    return `<svg viewBox="0 0 600 165" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;display:block;margin:0 auto;" font-family="system-ui,sans-serif">
      <defs><marker id="${mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0f172a"/></marker></defs>
      <rect x="8" y="8" width="584" height="149" rx="8" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>
      <line x1="24" y1="62" x2="100" y2="62" stroke="#0f172a" stroke-width="1.8" marker-end="url(#${mid})"/>
      <text x="58" y="51" text-anchor="middle" font-size="13" font-style="italic" font-family="Georgia,serif" fill="#0f172a">W(s)</text>
      <circle cx="116" cy="62" r="12" fill="#fff" stroke="#0f172a" stroke-width="1.8"/>
      <text x="96" y="52" font-size="12" font-weight="700">+</text><text x="125" y="90" font-size="14" fill="#dc2626" font-weight="700">−</text>
      <line x1="128" y1="62" x2="196" y2="62" stroke="#0f172a" stroke-width="1.8" marker-end="url(#${mid})"/>
      <text x="162" y="51" text-anchor="middle" font-size="12.5" font-style="italic" font-family="Georgia,serif" fill="#0f172a">E(s)</text>
      <rect x="202" y="38" width="108" height="48" rx="6" fill="#f0f9ff" stroke="#0073a5" stroke-width="2"/>
      <text x="256" y="67" text-anchor="middle" font-size="14" font-family="Georgia,serif" font-weight="700" fill="#0f172a"><tspan font-style="italic">G</tspan><tspan baseline-shift="sub" font-size="72%">R</tspan>(<tspan font-style="italic">s</tspan>)</text>
      <line x1="310" y1="62" x2="366" y2="62" stroke="#0f172a" stroke-width="1.8" marker-end="url(#${mid})"/>
      <rect x="372" y="38" width="112" height="48" rx="6" fill="#f0f9ff" stroke="#0073a5" stroke-width="2"/>
      <text x="428" y="67" text-anchor="middle" font-size="14" font-family="Georgia,serif" font-weight="700" fill="#0f172a"><tspan font-style="italic">G</tspan><tspan baseline-shift="sub" font-size="72%">S</tspan>(<tspan font-style="italic">s</tspan>)</text>
      <line x1="484" y1="62" x2="572" y2="62" stroke="#0f172a" stroke-width="1.8" marker-end="url(#${mid})"/>
      <text x="548" y="51" text-anchor="middle" font-size="13" font-style="italic" font-family="Georgia,serif" fill="#0f172a">Y(s)</text>
      <circle cx="520" cy="62" r="3.5" fill="#0f172a"/>
      <polyline points="520,62 520,132 116,132 116,78" fill="none" stroke="#0f172a" stroke-width="1.8" marker-end="url(#${mid})"/>
    </svg><div class="diagram-caption">Abb.: Blockschaltbild des geschlossenen Standardregelkreises</div>`;
  }
  if (txt.includes("bode") && q.type !== "ddmarker") {
    return `<svg viewBox="0 0 580 220" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;display:block;margin:0 auto;" font-family="system-ui,sans-serif">
      <rect x="8" y="8" width="564" height="204" rx="8" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>
      <rect x="64" y="20" width="484" height="76" fill="#fff" stroke="#64748b" stroke-width="1.2"/>
      <rect x="64" y="114" width="484" height="74" fill="#fff" stroke="#64748b" stroke-width="1.2"/>
      <g stroke="#e2e8f0"><line x1="185" y1="20" x2="185" y2="188"/><line x1="306" y1="20" x2="306" y2="188"/><line x1="427" y1="20" x2="427" y2="188"/></g>
      <polyline points="64,34 210,34 360,66 544,92" fill="none" stroke="#0073a5" stroke-width="2.2"/>
      <path d="M 64 124 Q 210 126, 306 151 T 544 178" fill="none" stroke="#0f766e" stroke-width="2.2"/>
      <text x="58" y="34" text-anchor="end" font-size="10.5" fill="#334155">|G| [dB]</text>
      <text x="58" y="128" text-anchor="end" font-size="10.5" fill="#334155">φ [°]</text>
      <text x="306" y="204" text-anchor="middle" font-size="11" fill="#334155">Kreisfrequenz ω (logarithmisch)</text>
    </svg><div class="diagram-caption">Abb.: Vorlage Bode-Diagramm (Amplituden- und Phasengang)</div>`;
  }
  if (txt.includes("hurwitz") || txt.includes("pol") || txt.includes("stabil")) {
    return `<svg viewBox="0 0 560 190" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;display:block;margin:0 auto;" font-family="system-ui,sans-serif">
      <defs><marker id="${mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0f172a"/></marker></defs>
      <rect x="8" y="8" width="544" height="174" rx="8" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>
      <rect x="44" y="30" width="236" height="136" fill="#ecfdf5"/>
      <rect x="280" y="30" width="236" height="136" fill="#fef2f2"/>
      <rect x="44" y="30" width="472" height="136" fill="none" stroke="#cbd5e1" stroke-width="1"/>
      <line x1="44" y1="98" x2="522" y2="98" stroke="#0f172a" stroke-width="1.6" marker-end="url(#${mid})"/>
      <line x1="280" y1="166" x2="280" y2="22" stroke="#0f172a" stroke-width="1.6" marker-end="url(#${mid})"/>
      <text x="528" y="102" font-size="11.5" font-family="Georgia,serif">Re{<tspan font-style="italic">s</tspan>}</text>
      <text x="280" y="16" text-anchor="middle" font-size="11.5" font-family="Georgia,serif">Im{<tspan font-style="italic">s</tspan>}</text>
      <text x="162" y="50" text-anchor="middle" font-size="12" fill="#166534" font-weight="700">Stabil (Re{s} &lt; 0)</text>
      <text x="398" y="50" text-anchor="middle" font-size="12" fill="#991b1b" font-weight="700">Instabil (Re{s} &gt; 0)</text>
    </svg><div class="diagram-caption">Abb.: Polverteilung in der komplexen s-Ebene</div>`;
  }
  return "";
}

function renderWrittenPaperView(att) {
  const sheet = document.getElementById("written-paper-sheet");
  const qs = att.exam?.questions || [];
  const durMin = att.duration_sec ? Math.round(att.duration_sec / 60) : "∞";

  const ptsHeaders = qs.map((_, i) => `<th>Aufg. ${i + 1}</th>`).join("") + `<th>Summe</th>`;
  const ptsMax = qs.map((q) => `<td>${q.points} P.</td>`).join("") + `<td><strong>${att.max_score} P.</strong></td>`;

  sheet.innerHTML = `
    <div class="paper-header">
      <div class="paper-uni">
        <span>Schriftliche Probeklausur</span>
        <span>${att.notebook_name}</span>
      </div>
      <h1 class="paper-title">${att.title}</h1>
      <div class="paper-meta-grid">
        <div><strong>Bearbeitungszeit:</strong> ${durMin} Min.</div>
        <div><strong>Hilfsmittel:</strong> Formelsammlung, TR</div>
        <div><strong>Gesamtpunkte:</strong> ${att.max_score} Punkte</div>
      </div>
      <table class="paper-points-table">
        <thead><tr>${ptsHeaders}</tr></thead>
        <tbody><tr>${ptsMax}</tr></tbody>
      </table>
    </div>
    ${qs
      .map((q, idx) => {
        const ans = state.answers[q.id];
        const diag = getDiagramHtml(q);
        const hintHtml =
          att.mode === "training" && (q.hint_1 || q.hint_2)
            ? `<div class="hints-box" style="margin-top:8px;">
                 ${q.hint_1 ? `<button type="button" class="btn-secondary-sm" onclick="document.getElementById('wh1-${q.id}').classList.toggle('hidden')">💡 Tipp 1</button>` : ""}
                 ${q.hint_2 ? `<button type="button" class="btn-secondary-sm" onclick="document.getElementById('wh2-${q.id}').classList.toggle('hidden')">🧩 Ansatz</button>` : ""}
                 ${q.hint_1 ? `<div id="wh1-${q.id}" class="hint-text hidden">${formatMdLite(q.hint_1)}</div>` : ""}
                 ${q.hint_2 ? `<div id="wh2-${q.id}" class="hint-text hidden">${formatMdLite(q.hint_2)}</div>` : ""}
               </div>`
            : "";

        let inputHtml = "";
        if (q.type === "ddmarker") {
          const fVal = ans?.f ? `${Number(ans.f).toFixed(1)} Hz` : "Noch nicht markiert";
          inputHtml = `
            <div class="bode-wrap" style="margin-top:10px;">
              <canvas id="wbode-${q.id}" width="640" height="310" class="bode-canvas"></canvas>
              <div class="bode-chip-bar">
                <span class="marker-chip">⌖ Grenzfrequenz</span>
                <span class="muted">Klicken/Ziehen: <strong id="wbode-ro-${q.id}">${fVal}</strong></span>
              </div>
            </div>`;
        } else if (q.type === "calculated") {
          const val = ans?.value ?? "";
          const unit = ans?.unit ?? "";
          const units = q.config?.units || [];
          inputHtml = `
            <div class="calc-row">
              <label><strong>Ergebnis:</strong></label>
              <input id="wcalc-${q.id}" type="text" inputmode="decimal" class="calc-input" value="${String(val).replace(/"/g, "&quot;")}"
                oninput="state.answers['${q.id}']={value:this.value,unit:document.getElementById('wunit-${q.id}')?.value||''};scheduleAutoSave();" placeholder="Zahlenwert" />
              ${
                units.length
                  ? `<select id="wunit-${q.id}" class="calc-unit" onchange="state.answers['${q.id}']={value:document.getElementById('wcalc-${q.id}').value,unit:this.value};scheduleAutoSave();">
                      <option value="">Einheit...</option>
                      ${units.map((u) => `<option value="${u.label}" ${unit === u.label ? "selected" : ""}>${u.label}</option>`).join("")}
                    </select>`
                  : `<span class="muted">${q.config?.expected_unit || ""}</span>`
              }
            </div>`;
        } else {
          const txt = ans?.text ?? "";
          const imgUrl = (ans?.image_url ?? "").replace(/^\//, "");
          inputHtml = `
            <textarea id="winp-${q.id}" class="written-textarea" placeholder="Lösung / Rechenweg hier eintragen oder Handschrift-Foto hochladen..."
              oninput="onWrittenChange('${q.id}', 'winp-${q.id}')">${txt}</textarea>
            <div class="photo-upload-row">
              <label class="btn-secondary-sm" style="cursor:pointer;">
                📷 Handschrift-Foto aufnehmen / hochladen
                <input type="file" accept="image/*" capture="environment" class="hidden" onchange="uploadHandwriting('${q.id}', this, 'whw-${q.id}')" />
              </label>
              <span class="muted" id="whw-${q.id}">${imgUrl ? "Foto gespeichert ✓" : "Optional (für AGY-Korrektur)"}</span>
            </div>
            ${imgUrl ? `<img src="${imgUrl}" class="photo-preview" alt="Handschrift" />` : ""}`;
        }

        return `
        <section class="paper-question">
          <div class="paper-q-head">
            <div class="paper-q-title">Aufgabe ${idx + 1}: ${q.title}</div>
            <div class="paper-q-pts">${q.points} Punkte</div>
          </div>
          <div class="paper-q-body">${formatMdLite(getPromptMd(q))}</div>
          ${diag ? `<div class="paper-diagram">${diag}</div>` : ""}
          ${hintHtml}
          ${q.type === "ddmarker" ? inputHtml : `<div class="paper-work-space"></div>
          <details class="paper-answer-drawer no-print" ${ans ? "open" : ""}>
            <summary>Lösung oder Foto einreichen (Aufgabe ${idx + 1})</summary>
            <div class="paper-answer-inner">${inputHtml}</div>
          </details>`}
        </section>`;
      })
      .join("")}
  `;

  renderMath(sheet);
  qs.forEach((q) => {
    if (q.type === "ddmarker") {
      initBodeCanvas(q, `wbode-${q.id}`, `wbode-ro-${q.id}`);
    }
  });
}

/* Formula Drawer */
function toggleFormulaDrawer(kind = "moodle") {
  if (kind === "written") {
    document.getElementById("written-formula-drawer").classList.toggle("hidden");
    return;
  }
  if (kind === "single") {
    document.getElementById("single-formula-drawer").classList.toggle("hidden");
    return;
  }
  const drawer = document.getElementById("formula-drawer");
  const ws = document.getElementById("moodle-workspace");
  const isHidden = drawer.classList.contains("hidden");
  drawer.classList.toggle("hidden", !isHidden);
  ws.classList.toggle("with-formula", isHidden);
}

function populateFormulaDrawer() {
  const pdf = state.documents.find((d) => d.doc_type === "formula_sheet");
  const pdfUrl = (pdf?.url || "").replace(/^\//, "");
  const html = pdf
    ? `<iframe src="${pdfUrl}"></iframe>`
    : `<h4>Kurzformeln (Regelungstechnik &amp; Messtechnik)</h4>
      <p><strong>PT1-Glied:</strong> $G(s) = \\frac{K_P}{T_1 s + 1}$, Grenzfrequenz $\\omega_g = \\frac{1}{T_1}$, $f_g = \\frac{1}{2\\pi T_1}$</p>
      <p><strong>Standardregelkreis:</strong> $G_w(s) = \\frac{G_0(s)}{1 + G_0(s)}$</p>
      <p><strong>Spannungsteiler-Empfindlichkeit:</strong> $E = \\frac{\\partial u_s}{\\partial R_s} = U_0 \\frac{R_v}{(R_v + R_s)^2}$</p>
      <p><strong>DMS-Viertelbrücke:</strong> $\\frac{U_d}{U_0} \\approx \\frac{1}{4} k \\cdot \\varepsilon$</p>
      <p><strong>4..20 mA Stromschleife:</strong> $I = 4\\,\\text{mA} + 16\\,\\text{mA} \\cdot \\frac{x}{x_{\\max}}$</p>
      <p class="muted">Tipp: Im Konfigurator kannst du deine eigene Formelsammlung als PDF hochladen.</p>`;

  ["formula-drawer-body", "written-formula-drawer-body", "single-formula-drawer-body"].forEach((id) => {
    const body = document.getElementById(id);
    if (body) {
      body.innerHTML = html;
      if (!pdf) renderMath(body);
    }
  });
}

/* =========================================================
   SINGLE-TASK FOCUS LEARNING MODE (1 Aufgabe)
   ========================================================= */
function renderSingleLearnView(att) {
  const q = att.exam?.questions?.[0];
  if (!q) return showDashboard();
  state.currentQIdx = 0;

  document.getElementById("single-subject-tag").textContent = `${att.notebook_name} · Einzelaufgabe`;
  document.getElementById("single-topic-pill").textContent = q.topic || att.notebook_name;
  document.getElementById("single-points-label").textContent = `${Number(q.points).toFixed(2).replace(".", ",")} Punkte`;
  document.getElementById("single-title").textContent = q.title || "Übungsaufgabe";

  const promptEl = document.getElementById("single-prompt");
  promptEl.innerHTML = formatMdLite(q.prompt_md);
  renderMath(promptEl);

  const diagBox = document.getElementById("single-diagram-box");
  const diagHtml = getDiagramHtml(q);
  if (diagHtml) {
    diagBox.innerHTML = diagHtml;
    diagBox.classList.remove("hidden");
  } else {
    diagBox.innerHTML = "";
    diagBox.classList.add("hidden");
  }

  document.getElementById("single-hint-1").classList.add("hidden");
  document.getElementById("single-hint-2").classList.add("hidden");
  const fb = document.getElementById("single-feedback");
  fb.classList.add("hidden");
  fb.classList.remove("ok", "wrong");

  // Render widget into #single-widget reusing exact same interactive controls
  const origWidget = document.getElementById("q-widget");
  const singleWidget = document.getElementById("single-widget");
  // Render directly into singleWidget by swapping target cleanly
  renderQuestionWidgetInto(q, singleWidget);
}

function renderQuestionWidgetInto(q, box) {
  const ans = state.answers[q.id];
  if (q.type === "calculated") {
    const val = ans?.value ?? "";
    const unit = ans?.unit ?? "";
    const units = q.config?.units || [];
    const unitSelect = units.length
      ? `<select id="calc-unit-sel" class="calc-unit" onchange="onCalcChange('${q.id}')">
          <option value="">Auswählen ...</option>
          ${units.map((u) => `<option value="${u.label}" ${unit === u.label ? "selected" : ""}>${u.label}</option>`).join("")}
        </select>`
      : `<span class="muted">${q.config?.expected_unit || ""}</span>`;
    box.innerHTML = `
      <div class="calc-row">
        <label for="calc-val-inp"><strong>Antwort:</strong></label>
        <input id="calc-val-inp" type="text" inputmode="decimal" class="calc-input" value="${String(val).replace(/"/g, "&quot;")}" oninput="onCalcChange('${q.id}')" placeholder="Zahlenwert" />
        ${unitSelect}
      </div>`;
  } else if (q.type === "multichoice") {
    const selected = new Set(Array.isArray(ans) ? ans : []);
    const opts = q.config?.options || [];
    box.innerHTML = `<div class="mc-list">${opts
      .map(
        (o) => `
      <label class="mc-option">
        <input type="checkbox" value="${o.id}" ${selected.has(o.id) ? "checked" : ""} onchange="onMcChangeIn('${q.id}', '${box.id}')" />
        <span><strong>${o.id}.</strong> ${formatMdLite(o.text)}</span>
      </label>`
      )
      .join("")}</div>`;
    renderMath(box);
  } else if (q.type === "ordering") {
    const items = Array.isArray(ans) && ans.length ? ans : [...(q.config?.items || [])];
    state.answers[q.id] = items;
    box.innerHTML = `<div class="order-container">${items
      .map(
        (item, i) => `
      <div class="order-card" draggable="true" data-idx="${i}" ondragstart="onOrderDragStart(event, ${i})" ondragover="event.preventDefault()" ondrop="onOrderDropSingle(event, '${q.id}', ${i}, '${box.id}')">
        <div class="order-left">
          <span class="drag-grip">⋮⋮</span>
          <span>${formatMdLite(item)}</span>
        </div>
        <div class="order-btns">
          <button type="button" onclick="moveOrderItemSingle('${q.id}', ${i}, -1, '${box.id}')" ${i === 0 ? "disabled" : ""}>↑</button>
          <button type="button" onclick="moveOrderItemSingle('${q.id}', ${i}, 1, '${box.id}')" ${i === items.length - 1 ? "disabled" : ""}>↓</button>
        </div>
      </div>`
      )
      .join("")}</div>`;
  } else if (q.type === "ddmarker") {
    const fVal = ans?.f ? `${Number(ans.f).toFixed(1)} Hz` : "Noch nicht gesetzt";
    box.innerHTML = `
      <div class="bode-wrap">
        <canvas id="single-bode-canvas" width="640" height="320" class="bode-canvas"></canvas>
        <div class="bode-chip-bar">
          <span class="marker-chip">Grenzfrequenz</span>
          <span class="muted">Klicken/Ziehen: <strong id="single-bode-ro">${fVal}</strong></span>
        </div>
      </div>`;
    initBodeCanvas(q, "single-bode-canvas", "single-bode-ro");
  } else {
    const txt = ans?.text ?? "";
    const imgUrl = (ans?.image_url ?? "").replace(/^\//, "");
    box.innerHTML = `
      <textarea id="single-written-inp" class="written-textarea" placeholder="Lösung oder Rechenweg hier eingeben – oder Foto hochladen..." oninput="onWrittenChange('${q.id}', 'single-written-inp')">${txt}</textarea>
      <div class="photo-upload-row">
        <label class="btn-secondary-sm" style="cursor:pointer;">
          Handschrift-Foto hochladen
          <input type="file" accept="image/*" capture="environment" class="hidden" onchange="uploadHandwritingSingle('${q.id}', this)" />
        </label>
        <span class="muted" id="single-hw-status">${imgUrl ? "Foto gespeichert" : "Optional"}</span>
      </div>
      ${imgUrl ? `<img src="${imgUrl}" class="photo-preview" alt="Handschrift" />` : ""}`;
  }
}

function onMcChangeIn(qid, boxId) {
  const checked = Array.from(document.querySelectorAll(`#${boxId} input[type=checkbox]:checked`)).map((c) => c.value);
  state.answers[qid] = checked;
  scheduleAutoSave();
}

function onOrderDropSingle(e, qid, targetIdx, boxId) {
  e.preventDefault();
  if (dragSrcIdx === null || dragSrcIdx === targetIdx) return;
  const arr = [...state.answers[qid]];
  const [moved] = arr.splice(dragSrcIdx, 1);
  arr.splice(targetIdx, 0, moved);
  state.answers[qid] = arr;
  dragSrcIdx = null;
  renderQuestionWidgetInto(state.currentAttempt.exam.questions[0], document.getElementById(boxId));
  scheduleAutoSave();
}

function moveOrderItemSingle(qid, idx, delta, boxId) {
  const arr = [...state.answers[qid]];
  const nIdx = idx + delta;
  if (nIdx < 0 || nIdx >= arr.length) return;
  [arr[idx], arr[nIdx]] = [arr[nIdx], arr[idx]];
  state.answers[qid] = arr;
  renderQuestionWidgetInto(state.currentAttempt.exam.questions[0], document.getElementById(boxId));
  scheduleAutoSave();
}

async function uploadHandwritingSingle(qid, input) {
  const file = input.files?.[0];
  if (!file || !state.currentAttempt) return;
  const fd = new FormData();
  fd.append("file", file);
  const st = document.getElementById("single-hw-status");
  if (st) st.textContent = "Wird hochgeladen...";
  try {
    const res = await apiFetch(`/api/exams/${state.currentAttempt.id}/upload-handwriting/${qid}`, {
      method: "POST",
      body: fd,
    });
    const prev = typeof state.answers[qid] === "object" ? state.answers[qid] : {};
    state.answers[qid] = { ...prev, image_url: res.image_url };
    renderQuestionWidgetInto(state.currentAttempt.exam.questions[0], document.getElementById("single-widget"));
  } catch (err) {
    alert("Foto-Upload fehlgeschlagen: " + err.message);
  }
}

function revealSingleHint(num) {
  const q = state.currentAttempt?.exam?.questions?.[0];
  if (!q) return;
  const el = document.getElementById(`single-hint-${num}`);
  el.innerHTML = formatMdLite(num === 1 ? q.hint_1 : q.hint_2);
  el.classList.remove("hidden");
  renderMath(el);
}

async function checkSingleTask() {
  const att = state.currentAttempt;
  if (!att) return;
  const q = att.exam.questions[0];
  const btn = document.getElementById("btn-single-check");
  btn.disabled = true;
  btn.textContent = "Wird geprüft...";
  try {
    const data = await apiFetch(`/api/exams/${att.id}/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        answers: state.answers,
        flags: [],
        scratchpads: state.scratchpads,
        elapsed_sec: state.elapsedSec,
      }),
    });
    state.currentAttempt = data.attempt;
    const r = data.attempt.grading?.results?.[q.id] || { earned: 0, possible: q.points, is_correct: false, feedback: "" };
    const fb = document.getElementById("single-feedback");
    fb.classList.remove("hidden", "ok", "wrong");
    fb.classList.add(r.is_correct ? "ok" : "wrong");
    fb.innerHTML = `
      <div class="row-between" style="margin-bottom:6px;">
        <strong>${r.is_correct ? "Richtig gelöst" : "Noch nicht ganz richtig"}</strong>
        <strong>${r.earned} / ${r.possible} Punkte</strong>
      </div>
      <div style="margin-bottom:10px;">${r.feedback}</div>
      <div style="background:#fff;padding:12px;border-radius:8px;border:1px solid var(--border);">
        <strong>Musterlösung:</strong><br>${formatMdLite(q.solution_md)}
      </div>`;
    renderMath(fb);
  } catch (err) {
    alert("Fehler beim Prüfen: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Antwort prüfen";
  }
}

async function nextSingleTask(useAgy = false) {
  const cfg = state.currentAttempt?.config || getCurrentConfig();
  const nextCfg = { ...cfg, mode: "single", num_questions: 1, duration_min: 0 };
  if (useAgy) {
    const res = await apiFetch("/api/agy/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_type: "generate_exam", payload: nextCfg }),
    });
    openAgyWait(res.job.id, "generate_exam", `Einzelaufgabe #${res.job.id} (${nextCfg.notebook_name}) gespeichert!`);
  } else {
    const data = await apiFetch("/api/exams/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(nextCfg),
    });
    loadAttemptIntoExam(data.attempt);
  }
}

/* PDF Export (separate Klausurbogen vs Musterlösung) */
function printExamPdf(mode) {
  const att = state.currentAttempt;
  if (!att) return;
  const sheet = document.getElementById("print-sheet");
  const isSol = mode === "solution";
  sheet.innerHTML = `
    <h1>${att.title} ${isSol ? "– MUSTERLÖSUNG" : "– KLAUSURBOGEN"}</h1>
    <p>Fach: ${att.notebook_name} · Aufgaben: ${att.exam.questions.length} · Gesamtpunkte: ${att.max_score}</p>
    <hr />
    ${att.exam.questions
      .map(
        (q, i) => `
      <div class="print-q">
        <h3>Aufgabe ${i + 1}: ${q.title} (${q.points} Pkt.)</h3>
        <div>${formatMdLite(getPromptMd(q))}</div>
        ${getDiagramHtml(q) ? `<div style="margin:10px 0;">${getDiagramHtml(q)}</div>` : ""}
        ${
          isSol
            ? `<div style="margin-top:8px;background:#f4f4f4;padding:8px;"><strong>Lösung:</strong><br>${formatMdLite(getSolutionMd(q))}</div>`
            : `<div style="height:80px;"></div>`
        }
      </div>`
      )
      .join("")}`;
  renderMath(sheet);
  setTimeout(() => window.print(), 250);
}

/* Settings Modal */
async function openSettingsModal() {
  document.getElementById("settings-modal").classList.remove("hidden");
  try {
    const s = await apiFetch("/api/settings");
    document.getElementById("gemini-key-status").textContent = s.gemini_configured
      ? `Aktueller Key: ${s.gemini_key_masked}`
      : "Noch kein Key gesetzt (parametrischer HSD-Aufgabenpool aktiv).";
  } catch {}
}

function closeSettingsModal() {
  document.getElementById("settings-modal").classList.add("hidden");
}

async function saveSettings() {
  const key = document.getElementById("gemini-key-input").value;
  await apiFetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gemini_api_key: key }),
  });
  document.getElementById("gemini-key-input").value = "";
  closeSettingsModal();
  await loadInfo();
}

/* =========================================================
   AGY PROTOKOLL (JOB QUEUE + AUTO-POLLING WAIT SCREEN)
   ========================================================= */
let agyPollInterval = null;

async function startAgyExam(weakSpot = false) {
  const cfg = getCurrentConfig();
  if (!cfg.notebook_id) {
    cfg.notebook_id = "manual";
    cfg.notebook_name = "Regelungstechnik";
  }
  try {
    const res = await apiFetch("/api/agy/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_type: "generate_exam",
        payload: { ...cfg, weak_spot: weakSpot },
      }),
    });
    openAgyWait(res.job.id, "generate_exam", `Klausur-Auftrag #${res.job.id} (${cfg.notebook_name}) gespeichert!`);
  } catch (err) {
    alert("Fehler beim Speichern des AGY-Auftrags: " + err.message);
  }
}

async function submitForAgyGrading() {
  if (!state.currentAttempt) return;
  stopTimer();
  await autoSave();
  try {
    const res = await apiFetch("/api/agy/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_type: "grade_exam",
        attempt_id: state.currentAttempt.id,
        payload: {
          attempt_id: state.currentAttempt.id,
          notebook_name: state.currentAttempt.notebook_name,
          title: state.currentAttempt.title,
        },
      }),
    });
    openAgyWait(res.job.id, "grade_exam", `Korrektur-Auftrag #${res.job.id} (inkl. Handschrift) gespeichert!`);
  } catch (err) {
    alert("Fehler beim Speichern des Korrektur-Auftrags: " + err.message);
  }
}

function openAgyWait(jobId, jobType, msg) {
  document.getElementById("agy-wait-msg").textContent = msg;
  document.getElementById("agy-wait-status").textContent = `Auftrag #${jobId} wartet auf Antigravity...`;
  document.getElementById("agy-wait-modal").classList.remove("hidden");
  if (agyPollInterval) clearInterval(agyPollInterval);
  agyPollInterval = setInterval(async () => {
    try {
      const data = await apiFetch(`/api/agy/jobs/${jobId}`);
      const job = data.job;
      if (job.status === "done") {
        cancelAgyWait();
        if (jobType === "generate_exam" && job.attempt_id) {
          const attData = await apiFetch(`/api/exams/${job.attempt_id}`);
          loadAttemptIntoExam(attData.attempt);
        } else if (jobType === "grade_exam" && job.attempt_id) {
          await openAttemptResult(job.attempt_id);
        }
      }
    } catch {}
  }, 3000);
}

function cancelAgyWait() {
  if (agyPollInterval) {
    clearInterval(agyPollInterval);
    agyPollInterval = null;
  }
  document.getElementById("agy-wait-modal").classList.add("hidden");
}
