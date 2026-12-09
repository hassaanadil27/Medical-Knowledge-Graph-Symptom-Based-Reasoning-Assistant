/* =========================================================================
   Medical Knowledge Graph & Symptom-Based Reasoning Assistant
   Group 3 · Awais Khan · M Hassaan Adil
   Vanilla JavaScript frontend. No build step, no framework, no tracking.
   ========================================================================= */

"use strict";

(() => {
  /* ---------------------------------------------------------------------
     Configuration and state
     --------------------------------------------------------------------- */
  const apiBase =
    window.location.protocol === "file:" ? "http://127.0.0.1:8000/api" : "/api";

  const state = {
    apiBase,
    meta: null,
    symptoms: [],
    riskFactors: [],
    rules: [],
    safetyRules: [],
    sources: [],
    demos: [],
    explorerItems: [],
    explorerLoaded: false,
    explorerActive: null,
    explorerFilter: "all",
    ruleFilter: "all",
    selected: new Map(),
    selectedRisk: new Set(),
    lastAnalysis: null,
    cy: null,
    graphView: "overview",
    graphFocus: null,
    suggestions: [],
    suggestionIndex: -1,
    bootError: null,
  };

  const COMMON_SYMPTOMS = [
    "fever", "cough", "headache", "fatigue", "sore-throat",
    "shortness-of-breath", "nausea", "diarrhea", "rash", "dizziness",
  ];

  const TYPE_LABELS = {
    disease: "Condition",
    symptom: "Symptom",
    riskFactor: "Risk factor",
    specialist: "Specialist",
    source: "Source",
  };

  const TYPE_CLASS = {
    disease: "dot-disease",
    symptom: "dot-symptom",
    riskFactor: "dot-risk",
    specialist: "dot-specialist",
    source: "dot-source",
  };

  const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------------------------------------------------------------
     Small helpers
     --------------------------------------------------------------------- */
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ESCAPES[char]);

  const normalise = (value) =>
    String(value ?? "")
      .toLowerCase()
      .replace(/[^a-z0-9 ]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();

  function toast(message, isError = false) {
    const node = $("#toast");
    node.textContent = message;
    node.classList.toggle("is-error", isError);
    node.hidden = false;
    window.clearTimeout(toast._timer);
    toast._timer = window.setTimeout(() => {
      node.hidden = true;
    }, 5200);
  }

  async function api(path, options = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(state.apiBase + path, {
        ...options,
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
      if (!response.ok) {
        const detail =
          (payload && (payload.detail || payload.message)) ||
          `The server returned an error (HTTP ${response.status}).`;
        throw new Error(typeof detail === "string" ? detail : "The request could not be completed.");
      }
      return payload;
    } catch (error) {
      if (error.name === "AbortError") {
        throw new Error("The server did not respond in time. Please try again.");
      }
      if (error instanceof TypeError) {
        throw new Error(
          "Cannot reach the backend. Start it with: uvicorn backend.main:app --reload"
        );
      }
      throw error;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function debounce(fn, delay) {
    let timer = null;
    return (...args) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => fn(...args), delay);
    };
  }

  function sourcesChips(sources) {
    if (!sources || !sources.length) {
      return '<p class="empty-state">No source recorded.</p>';
    }
    return sources
      .map(
        (source) => `
        <a class="source-chip" href="${esc(source.url)}" target="_blank" rel="noopener noreferrer"
           title="${esc(source.supports)} (accessed ${esc(source.accessed)})">
          <span class="publisher">${esc(source.publisher)}</span>
          <span>${esc(source.name)} ↗</span>
        </a>`
      )
      .join(" ");
  }

  function triplesTable(triples) {
    if (!triples || !triples.length) {
      return '<p class="empty-state">No triples to display.</p>';
    }
    return `
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Subject</th><th scope="col">Relationship</th><th scope="col">Object</th></tr></thead>
          <tbody>
            ${triples
              .map(
                (triple) => `
              <tr>
                <td class="triple-node">${esc(triple.subject)}</td>
                <td class="triple-predicate">${esc(triple.predicate)}</td>
                <td class="triple-node">${esc(triple.object)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  }

  function badge(text, variant) {
    return `<span class="badge badge-${esc(variant)}">${esc(text)}</span>`;
  }

  const levelVariant = (key) => (["strong", "moderate", "limited"].includes(key) ? key : "weak");

  /* ---------------------------------------------------------------------
     Navigation and routing
     --------------------------------------------------------------------- */
  const VIEWS = ["home", "analyze", "explorer", "rules", "sources", "about"];

  function closeNav() {
    const nav = $("#primary-nav");
    const toggle = $("#nav-toggle");
    nav.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
  }

  function route() {
    const requested = window.location.hash.replace("#", "").split("?")[0];
    const view = VIEWS.includes(requested) ? requested : "home";

    $$("[data-view]").forEach((section) => {
      section.hidden = section.dataset.view !== view;
    });

    $$("#primary-nav a").forEach((link) => {
      if (link.dataset.route === view) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });

    closeNav();
    if (view === "explorer") {
      openExplorer();
    }

    const titles = {
      home: "Medical Knowledge Graph & Symptom-Based Reasoning Assistant",
      analyze: "Symptom analysis · Medical Knowledge Graph Assistant",
      explorer: "Knowledge graph explorer · Medical Knowledge Graph Assistant",
      rules: "Reasoning rules · Medical Knowledge Graph Assistant",
      sources: "Medical sources · Medical Knowledge Graph Assistant",
      about: "Safety and scope · Medical Knowledge Graph Assistant",
    };
    document.title = titles[view];

    window.scrollTo({ top: 0, behavior: REDUCED_MOTION ? "auto" : "smooth" });
  }

  function bindNavigation() {
    $("#nav-toggle").addEventListener("click", () => {
      const nav = $("#primary-nav");
      const open = nav.classList.toggle("is-open");
      $("#nav-toggle").setAttribute("aria-expanded", String(open));
    });

    $("#primary-nav").addEventListener("click", (event) => {
      if (event.target.closest("a")) closeNav();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeNav();
    });
  }

  /* ---------------------------------------------------------------------
     Home: dashboard, demos, sources, rules
     --------------------------------------------------------------------- */
  function renderStats() {
    const stats = (state.meta && state.meta.stats) || {};
    const cards = [
      { value: stats.diseases, label: "Conditions", sub: "common conditions" },
      { value: stats.symptoms, label: "Symptoms", sub: "with definitions and aliases" },
      { value: stats.risk_factors, label: "Risk factors", sub: "population associations" },
      { value: stats.rules, label: "Reasoning rules", sub: "named IF / THEN rules" },
      { value: stats.sources, label: "Medical sources", sub: "NHS · WHO · MedlinePlus" },
      {
        value: stats.triples,
        label: "RDF triples",
        sub: `${stats.relationship_triples || 0} medical relationships`,
      },
    ];
    $("#stats-grid").innerHTML = cards
      .map(
        (card) => `
        <div class="stat-card">
          <span class="stat-value">${esc(card.value ?? "—")}</span>
          <span class="stat-label">${esc(card.label)}</span>
          <span class="stat-sub">${esc(card.sub)}</span>
        </div>`
      )
      .join("");
  }

  function renderDemos() {
    if (!state.demos.length) {
      $("#demo-grid").innerHTML =
        '<p class="empty-state">No demonstration cases are available.</p>';
      return;
    }
    $("#demo-grid").innerHTML = state.demos
      .map((demo) => {
        const chips = demo.symptoms
          .map((id) => state.symptoms.find((symptom) => symptom.id === id))
          .filter(Boolean)
          .map((symptom) => `<span>${esc(symptom.name)}</span>`)
          .join("");
        return `
          <button class="demo-card" type="button" data-demo="${esc(demo.id)}">
            <span class="demo-tag">Demo</span>
            <strong>${esc(demo.name)}</strong>
            <span class="demo-desc">${esc(demo.description)}</span>
            <span class="demo-symptoms">${chips}</span>
          </button>`;
      })
      .join("");
  }

  function bindDemos() {
    $("#demo-grid").addEventListener("click", (event) => {
      const button = event.target.closest("[data-demo]");
      if (!button) return;
      const demo = state.demos.find((item) => item.id === button.dataset.demo);
      if (demo) applyDemo(demo);
    });
  }

  async function applyDemo(demo) {
    state.selected.clear();
    state.selectedRisk.clear();
    demo.symptoms.forEach((id) => {
      const symptom = state.symptoms.find((item) => item.id === id);
      if (symptom) state.selected.set(id, symptom.name);
    });
    (demo.risk_factors || []).forEach((id) => state.selectedRisk.add(id));

    renderSelectedSymptoms();
    renderSelectedRiskFactors();
    renderQuickSymptoms();
    if (window.location.hash !== "#analyze") {
      window.location.hash = "#analyze";
    }
    await runAnalysis();
  }

  /* ---------------------------------------------------------------------
     Symptom picker
     --------------------------------------------------------------------- */
  function symptomMatches(symptom, query) {
    if (!query) return true;
    const haystack = normalise(`${symptom.name} ${symptom.id} ${(symptom.aliases || []).join(" ")}`);
    return haystack.includes(query);
  }

  function renderSuggestions(query) {
    const list = $("#symptom-suggestions");
    const input = $("#symptom-search");
    const key = normalise(query);
    const matches = state.symptoms
      .filter((symptom) => !state.selected.has(symptom.id) && symptomMatches(symptom, key))
      .slice(0, 12);

    state.suggestions = matches;
    state.suggestionIndex = -1;
    input.removeAttribute("aria-activedescendant");

    if (!matches.length) {
      const message = state.symptoms.length
        ? "This symptom is not currently represented in the knowledge base. Try a different wording."
        : "Symptoms are still loading…";
      list.innerHTML = `<li class="suggestion-empty" role="presentation">${esc(message)}</li>`;
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }

    list.innerHTML = matches
      .map(
        (symptom, index) => `
        <li role="option" id="sugg-${index}" aria-selected="false">
          <button type="button" data-symptom="${esc(symptom.id)}">
            <span>${esc(symptom.name)}</span>
            <span class="suggestion-meta">${symptom.disease_count} condition${symptom.disease_count === 1 ? "" : "s"}${symptom.emergency ? " · emergency" : ""}</span>
          </button>
        </li>`
      )
      .join("");
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function closeSuggestions() {
    const list = $("#symptom-suggestions");
    list.hidden = true;
    $("#symptom-search").setAttribute("aria-expanded", "false");
    $("#symptom-search").removeAttribute("aria-activedescendant");
    state.suggestionIndex = -1;
  }

  function moveSuggestion(direction) {
    const options = $$("#symptom-suggestions [role='option']");
    if (!options.length) return;
    state.suggestionIndex =
      (state.suggestionIndex + direction + options.length) % options.length;
    options.forEach((option, index) => {
      option.setAttribute("aria-selected", String(index === state.suggestionIndex));
    });
    const active = options[state.suggestionIndex];
    $("#symptom-search").setAttribute("aria-activedescendant", active.id);
    const button = $("button", active);
    if (button) button.focus({ preventScroll: true });
  }

  function addSymptom(id) {
    const symptom = state.symptoms.find((item) => item.id === id);
    if (!symptom) return;
    if (state.selected.has(id)) {
      toast(`${symptom.name} is already selected.`);
      return;
    }
    state.selected.set(id, symptom.name);
    renderSelectedSymptoms();
    renderQuickSymptoms();
    renderSuggestions($("#symptom-search").value);
  }

  function removeSymptom(id) {
    state.selected.delete(id);
    renderSelectedSymptoms();
    renderQuickSymptoms();
  }

  function renderQuickSymptoms() {
    const container = $("#quick-symptoms");
    if (!state.symptoms.length) {
      container.innerHTML = '<p class="empty-state">Loading symptoms…</p>';
      return;
    }
    container.innerHTML = COMMON_SYMPTOMS.map((id) => {
      const symptom = state.symptoms.find((item) => item.id === id);
      if (!symptom) return "";
      const selected = state.selected.has(id);
      return `<button type="button" class="chip${selected ? " is-selected" : ""}" data-quick="${esc(id)}" aria-pressed="${selected}">
        ${esc(symptom.name)}${selected ? ' <span class="chip-check" aria-hidden="true"></span>' : ""}
      </button>`;
    }).join("");
  }

  function renderSelectedSymptoms() {
    const container = $("#selected-symptoms");
    const count = state.selected.size;
    $("#symptom-count-label").textContent = `${count} selected`;
    $("#selection-empty").hidden = count > 0;
    $("#remove-all-btn").hidden = count === 0;

    container.innerHTML = Array.from(state.selected.entries())
      .map(
        ([id, name]) => `
        <button type="button" class="chip is-selected" data-remove="${esc(id)}"
          aria-label="Remove ${esc(name)}">
          ${esc(name)}
          <span class="chip-remove" aria-hidden="true"></span>
        </button>`
      )
      .join("");
  }

  function renderRiskFactors() {
    const container = $("#risk-factor-list");
    if (!state.riskFactors.length) {
      container.innerHTML = '<p class="empty-state">Loading risk factors…</p>';
      return;
    }
    container.innerHTML = state.riskFactors
      .map(
        (risk) => `
        <label class="check-item" title="${esc(risk.definition)}">
          <input type="checkbox" value="${esc(risk.id)}" ${state.selectedRisk.has(risk.id) ? "checked" : ""}>
          <span>${esc(risk.name)}</span>
        </label>`
      )
      .join("");
  }

  function renderSelectedRiskFactors() {
    const container = $("#selected-risk");
    const names = Array.from(state.selectedRisk).map((id) => {
      const risk = state.riskFactors.find((item) => item.id === id);
      return { id, name: risk ? risk.name : id };
    });
    $("#risk-empty").hidden = names.length > 0;
    container.innerHTML = names
      .map(
        (risk) => `
        <button type="button" class="chip is-selected" data-remove-risk="${esc(risk.id)}"
          aria-label="Remove risk factor ${esc(risk.name)}">
          ${esc(risk.name)}
          <span class="chip-remove" aria-hidden="true"></span>
        </button>`
      )
      .join("");
  }

  function bindPicker() {
    const input = $("#symptom-search");
    const list = $("#symptom-suggestions");

    input.addEventListener("input", () => renderSuggestions(input.value));
    input.addEventListener("focus", () => {
      if (!input.value) renderSuggestions("");
      else renderSuggestions(input.value);
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        moveSuggestion(1);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        moveSuggestion(-1);
      } else if (event.key === "Enter") {
        if (state.suggestionIndex >= 0) {
          event.preventDefault();
          const symptom = state.suggestions[state.suggestionIndex];
          if (symptom) addSymptom(symptom.id);
          input.value = "";
          closeSuggestions();
        }
      } else if (event.key === "Escape") {
        closeSuggestions();
      }
    });

    // Keep focus in the search field while a suggestion is clicked.
    list.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", (event) => {
      const button = event.target.closest("[data-symptom]");
      if (!button) return;
      addSymptom(button.dataset.symptom);
      input.value = "";
      closeSuggestions();
      input.focus();
    });

    document.addEventListener("click", (event) => {
      if (!event.target.closest(".search-wrap")) closeSuggestions();
    });

    $("#quick-symptoms").addEventListener("click", (event) => {
      const button = event.target.closest("[data-quick]");
      if (!button) return;
      if (state.selected.has(button.dataset.quick)) removeSymptom(button.dataset.quick);
      else addSymptom(button.dataset.quick);
    });

    $("#selected-symptoms").addEventListener("click", (event) => {
      const button = event.target.closest("[data-remove]");
      if (button) removeSymptom(button.dataset.remove);
    });

    $("#selected-risk").addEventListener("click", (event) => {
      const button = event.target.closest("[data-remove-risk]");
      if (!button) return;
      state.selectedRisk.delete(button.dataset.removeRisk);
      renderSelectedRiskFactors();
      syncRiskCheckboxes();
    });

    $("#risk-factor-list").addEventListener("change", (event) => {
      const checkbox = event.target.closest("input[type='checkbox']");
      if (!checkbox) return;
      if (checkbox.checked) state.selectedRisk.add(checkbox.value);
      else state.selectedRisk.delete(checkbox.value);
      renderSelectedRiskFactors();
    });

    $("#remove-all-btn").addEventListener("click", clearSelection);
    $("#clear-btn").addEventListener("click", clearSelection);
    $("#analyze-btn").addEventListener("click", () => runAnalysis());
  }

  function syncRiskCheckboxes() {
    $$("#risk-factor-list input[type='checkbox']").forEach((checkbox) => {
      checkbox.checked = state.selectedRisk.has(checkbox.value);
    });
  }

  function clearSelection() {
    state.selected.clear();
    state.selectedRisk.clear();
    renderSelectedSymptoms();
    renderSelectedRiskFactors();
    renderQuickSymptoms();
    syncRiskCheckboxes();
    $("#picker-error").hidden = true;
    const results = $("#results-section");
    results.hidden = true;
    $("#results-body").innerHTML = "";
    state.lastAnalysis = null;
    $("#symptom-search").value = "";
    closeSuggestions();
    $("#symptom-search").focus();
  }

  /* ---------------------------------------------------------------------
     Analysis and results
     --------------------------------------------------------------------- */
  async function runAnalysis() {
    const errorBox = $("#picker-error");
    errorBox.hidden = true;

    if (!state.selected.size) {
      errorBox.textContent = "Please select at least one symptom before analysis.";
      errorBox.hidden = false;
      $("#symptom-search").focus();
      return;
    }

    const button = $("#analyze-btn");
    const original = button.textContent;
    button.disabled = true;
    button.textContent = "Analyzing…";

    try {
      const payload = {
        symptoms: Array.from(state.selected.keys()),
        risk_factors: Array.from(state.selectedRisk),
      };
      const data = await api("/analyze", { method: "POST", body: JSON.stringify(payload) });
      state.lastAnalysis = data;
      renderResults(data);
      $("#results-section").hidden = false;
      window.setTimeout(() => {
        $("#results-section").scrollIntoView({
          behavior: REDUCED_MOTION ? "auto" : "smooth",
          block: "start",
        });
      }, 80);
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
      toast(error.message, true);
    } finally {
      button.disabled = false;
      button.textContent = original;
    }
  }

  function renderSafetyAlerts(alerts) {
    if (!alerts || !alerts.length) return "";
    return alerts
      .map((alert) => {
        const levelBadge =
          alert.level === "emergency"
            ? badge("Emergency advisory", "emergency")
            : alert.level === "urgent"
              ? badge("Urgent advisory", "urgent")
              : badge("Caution", "caution");
        const sourceLinks = sourcesChips(alert.sources);
        return `
          <div class="notice ${alert.level === "emergency" ? "notice-emergency" : ""}">
            <strong>${levelBadge} ${esc(alert.name)}</strong>
            <p>${esc(alert.message)}</p>
            <p class="mini-note">${esc(alert.rationale)}</p>
            ${alert.sources && alert.sources.length ? `<div class="chip-row spaced">${sourceLinks}</div>` : ""}
          </div>`;
      })
      .join("");
  }

  function ruleBox(rule) {
    const [ifPart, thenPart = ""] = String(rule.statement || "").split(" THEN ");
    const ifText = ifPart.replace(/^IF\s+/, "");
    const matched = (rule.matched_conditions || []).map((item) => item.name);
    const missing = (rule.missing_conditions || []).map((item) => item.name);
    return `
      <div class="rule-box">
        <span class="rule-if"><span class="rule-keyword">IF</span>${esc(ifText)}</span>
        <span class="rule-then"><span class="rule-keyword">THEN</span><span class="rule-then-text">${esc(thenPart)}</span></span>
      </div>
      <div class="rule-meta">
        <span class="rule-id">${esc(rule.id)}</span>
        ${badge(`${rule.strength} strength`, rule.strength === "high" ? "high" : rule.strength === "low" ? "low" : "moderate")}
        <span>${esc(rule.name)}</span>
      </div>
      <p class="mini-note">
        <strong>Satisfied by:</strong> ${esc(matched.join(", ") || "—")}.
        ${missing.length ? `Conditions in the rule not reported: ${esc(missing.join(", "))}.` : ""}
      </p>
      <p class="mini-note">${esc(rule.rationale)}</p>
      ${rule.caution ? `<p class="mini-note rule-caution"><strong>Caution:</strong> ${esc(rule.caution)}</p>` : ""}`;
  }

  function scoreBreakdown(rows) {
    if (!rows || !rows.length) return "";
    return `
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Component</th><th scope="col">Weight</th><th scope="col">Value</th><th scope="col">What it means</th></tr></thead>
          <tbody>
            ${rows
              .map(
                (row) => `
              <tr>
                <td>${esc(row.label)}</td>
                <td>${row.weight ? `${row.weight}%` : "bonus"}</td>
                <td>${row.value_percent}%</td>
                <td>${esc(row.detail)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  }

  function renderResultCard(result, index) {
    const variant = levelVariant(result.match_level_key);
    const openFirst = index === 0 ? " open" : "";

    const matchedChips = (result.matched_symptoms || [])
      .map((item) => `<li class="is-matched">${esc(item.name)}</li>`)
      .join("");
    const absentChips = (result.unreported_symptoms || [])
      .map((item) => `<li class="is-absent">${esc(item.name)}</li>`)
      .join("");

    const riskItems = (result.risk_factors || [])
      .map(
        (risk) =>
          `<li>${esc(risk.name)}${risk.reported ? ' <strong class="risk-reported">· reported</strong>' : ""}</li>`
      )
      .join("");

    const consultationItems = (result.consultations || [])
      .map((item) => `<li>${esc(item.name)}${item.note ? ` — <span class="muted">${esc(item.note)}</span>` : ""}</li>`)
      .join("");

    return `
      <article class="result-card level-${esc(variant)}">
        <div class="result-head">
          <div>
            <p class="rank-label">Result ${index + 1} · Possible knowledge-base match</p>
            <div class="result-title">
              <h3>${esc(result.condition)}</h3>
              ${badge(result.match_level, variant)}
            </div>
            <p class="muted result-definition">${esc(result.definition)}</p>
          </div>
          <div class="result-score">
            <span class="score-value">${result.match_percent}%</span>
            <span class="score-label">Knowledge-base symptom match</span>
            <div class="score-bar" aria-hidden="true"><span style="width:${Math.min(100, result.match_percent)}%"></span></div>
            <button type="button" class="text-button is-tight" data-entity-detail="${esc(result.condition_id)}">Open in explorer →</button>
          </div>
        </div>

        <p class="result-explanation">${esc(result.explanation)}</p>

        <div class="result-grid">
          <div class="result-section">
            <h4>Reported symptoms matching this condition (${result.matched_count} of ${result.known_symptom_count})</h4>
            <ul class="symptom-list">${matchedChips || '<li class="is-absent">None</li>'}</ul>
            <h4>Other recorded symptoms (not reported)</h4>
            <ul class="symptom-list">${absentChips || '<li class="is-absent">None recorded</li>'}</ul>
            <p class="mini-note">These symptoms were not reported. They must not be read as absent.</p>
          </div>

          <div class="result-section">
            <h4>Risk factors in the knowledge base</h4>
            <ul class="mini-list">${riskItems || "<li>None recorded</li>"}</ul>
            <p class="mini-note">Risk factors describe associations in populations, not symptoms of an individual.</p>
            <h4>Usual consultation route</h4>
            <ul class="mini-list">${consultationItems || "<li>A general practitioner</li>"}</ul>
            <p class="mini-note">For educational purposes, this condition is commonly evaluated by a general physician or relevant specialist. This is not a personal recommendation.</p>
          </div>

          <div class="result-section">
            <h4>Why this result appeared</h4>
            <p class="mini-note is-compact">${esc(result.why)}</p>
            <h4>Sources</h4>
            <div class="chip-row">${sourcesChips(result.sources)}</div>
          </div>
        </div>

        <details class="disclosure"${openFirst}>
          <summary>Supporting medical facts (RDF triples)</summary>
          <div class="disclosure-body">
            ${triplesTable(result.supporting_facts)}
            <p class="mini-note">Source-supported facts read directly from the knowledge graph.</p>
          </div>
        </details>

        <details class="disclosure"${openFirst}>
          <summary>Reasoning rule applied</summary>
          <div class="disclosure-body">
            ${result.rule ? ruleBox(result.rule) : '<p class="mini-note">No named rule was satisfied. The result rests on symptom overlap alone.</p>'}
          </div>
        </details>

        <details class="disclosure">
          <summary>How the score was calculated</summary>
          <div class="disclosure-body">
            ${scoreBreakdown(result.score_breakdown)}
            <p class="mini-note">This percentage represents overlap between the entered symptoms and symptoms represented in the educational knowledge graph. It is NOT a probability that the user has the condition.</p>
          </div>
        </details>

        <details class="disclosure">
          <summary>General advice on when to seek care</summary>
          <div class="disclosure-body">
            <p class="mini-note">${esc(result.when_to_seek_care)}</p>
            <p class="mini-note"><strong>Clinical note:</strong> ${esc(result.note)}</p>
          </div>
        </details>
      </article>`;
  }

  function renderResults(data) {
    const results = data.results || [];
    const weak = data.weak_matches || [];
    const summary = data.match_summary || {};
    const unknown = data.unknown_symptoms || [];

    const timestamp = new Date().toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
    $("#results-timestamp").textContent = `Analyzed ${summary.reported_symptom_count || 0} symptom(s) · ${timestamp}`;

    const statChips = [
      `${summary.conditions_matched || 0} condition match(es)`,
      `${summary.strong || 0} strong`,
      `${summary.moderate || 0} moderate`,
      `${summary.limited || 0} limited`,
      `${summary.rules_fired || 0} rule(s) fired`,
    ]
      .map((text) => `<span>${esc(text)}</span>`)
      .join("");

    const selectedSummary = (data.reported_symptoms || [])
      .map((item) => `<span>${esc(item.name)}</span>`)
      .join("");
    const riskSummary = (data.reported_risk_factors || []).length
      ? `<span>Risk factors: ${esc((data.reported_risk_factors || []).map((r) => r.name).join(", "))}</span>`
      : "";

    const unknownNotice = unknown.length
      ? `<div class="notice notice-info">
           <strong>Not represented in this knowledge base</strong>
           <p>${esc(unknown.join(", "))} — ${
             unknown.length === 1
               ? "this symptom is not currently represented in the knowledge base, so it was ignored."
               : "these symptoms are not currently represented in the knowledge base, so they were ignored."
           } That does not mean ${unknown.length === 1 ? "it is" : "they are"} unimportant.</p>
         </div>`
      : "";

    const resultsHtml = results.length
      ? results.map((result, index) => renderResultCard(result, index)).join("")
      : `<div class="notice">
           <strong>No condition reached the two-symptom match threshold</strong>
           <p>This does not mean no condition is present. It means the prototype's small knowledge base has no strong overlap for this combination. Consider selecting other symptoms you actually have, or consult a healthcare professional for advice.</p>
         </div>`;

    const weakHtml = weak.length
      ? `<details class="disclosure">
           <summary>Other conditions with single-symptom overlap (${weak.length})</summary>
           <div class="disclosure-body">
             <p class="mini-note">A single shared symptom is very weak evidence, so these are listed separately and are not ranked as matches.</p>
             <ul class="mini-results">
               ${weak
                 .map(
                   (item) => `
                 <li>
                   <button type="button" data-entity-detail="${esc(item.condition_id)}">${esc(item.condition)}</button>
                   <span class="muted">${item.match_percent}% · ${esc(item.matched_symptoms.map((s) => s.name).join(", "))}</span>
                 </li>`
                 )
                 .join("")}
             </ul>
           </div>
         </details>`
      : "";

    const method = data.matching_method || {};

    $("#results-body").innerHTML = `
      <div class="summary-card">
        <h3>Knowledge-base comparison summary</h3>
        <p>${esc(data.summary_text)}</p>
        <div class="summary-stats">${statChips}</div>
        <div class="summary-stats spaced">
          <span>Selected symptoms</span>
          ${selectedSummary}
          ${riskSummary}
        </div>
      </div>

      ${renderSafetyAlerts(data.safety_alerts)}
      ${unknownNotice}

      <div class="results-list">
        ${resultsHtml}
      </div>

      ${weakHtml}

      <details class="card method-card">
        <summary>How this matching works, and what the percentage means</summary>
        <div class="method-body">
          <p class="mini-note"><strong>Formula:</strong> ${esc(method.formula)}</p>
          <p class="mini-note">${esc(method.score_meaning)}</p>
          <p class="mini-note"><strong>Labels:</strong> Strong ≥ ${esc(method.thresholds && method.thresholds.strong)}%, Moderate ≥ ${esc(method.thresholds && method.thresholds.moderate)}%, with at least ${esc(method.thresholds && method.thresholds.minimum_matched_symptoms)} matching symptoms. A condition with only one matching symptom is shown separately as a weak overlap.</p>
          <p class="mini-note">${esc(method.missing_information)}</p>
          <p class="mini-note">${esc(method.rule_note)}</p>
          <div class="notice notice-emergency">
            <strong>Educational Prototype — Not a Diagnostic Tool</strong>
            <p>${esc((data.disclaimer && data.disclaimer.text) || "")}</p>
            <p>${esc((data.disclaimer && data.disclaimer.emergency_note) || "")}</p>
          </div>
        </div>
      </details>`;

    // Let "Open in explorer" buttons navigate to the graph page.
    $$("#results-body [data-entity-detail]").forEach((button) => {
      button.addEventListener("click", () => openEntityInExplorer(button.dataset.entityDetail));
    });
  }

  /* ---------------------------------------------------------------------
     Explorer: lists, graph, details
     --------------------------------------------------------------------- */
  async function openExplorer() {
    if (!state.explorerLoaded) {
      state.explorerLoaded = true;
      try {
        const [diseases, symptoms, risks, specialists] = await Promise.all([
          api("/diseases"),
          api("/symptoms"),
          api("/risk-factors"),
          api("/specialists"),
        ]);
        state.explorerItems = [
          ...diseases.map((item) => ({ ...item, type: "disease" })),
          ...symptoms.map((item) => ({ ...item, type: "symptom" })),
          ...risks.map((item) => ({ ...item, type: "riskFactor" })),
          ...specialists.map((item) => ({ ...item, type: "specialist" })),
        ];
      } catch (error) {
        $("#explorer-results").innerHTML = `<li class="empty-state">${esc(error.message)}</li>`;
      }
      buildEntityDatalist();
    }
    renderExplorerList();
    ensureGraph();
  }

  function renderExplorerList() {
    const query = normalise($("#explorer-search").value);
    const matches = state.explorerItems
      .filter((item) => state.explorerFilter === "all" || item.type === state.explorerFilter)
      .filter((item) => {
        if (!query) return true;
        return normalise(`${item.name} ${item.id} ${item.definition || ""}`).includes(query);
      });
    // The rendered list is capped so the panel stays responsive, but the cap
    // is stated openly instead of silently hiding entities.
    const items = matches.slice(0, 80);

    if (!items.length) {
      $("#explorer-results").innerHTML =
        '<li class="empty-state">No entity matches this search. This term may not be represented in the knowledge base.</li>';
      return;
    }

    const countNote =
      matches.length > items.length
        ? `<li class="list-note">Showing the first ${items.length} of ${matches.length} matching entities. Use the search box to narrow the list.</li>`
        : "";

    $("#explorer-results").innerHTML =
      items
        .map(
          (item) => `
        <li>
          <button type="button" data-entity="${esc(item.id)}" data-type="${esc(item.type)}"
            class="${state.explorerActive === item.id ? "is-active" : ""}">
            <span class="entity-type-dot ${TYPE_CLASS[item.type]}" aria-hidden="true"></span>
            <span>${esc(item.name)}</span>
          </button>
        </li>`
        )
        .join("") + countNote;
  }

  function buildEntityDatalist() {
    const datalist = $("#entity-options");
    if (!datalist || datalist.childElementCount) return;
    datalist.innerHTML = state.explorerItems
      .map((item) => `<option value="${esc(item.name)}"></option>`)
      .join("");
  }

  function bindExplorer() {
    $("#explorer-search").addEventListener("input", debounce(renderExplorerList, 120));

    $("#explorer-filters").addEventListener("click", (event) => {
      const button = event.target.closest("[data-type]");
      if (!button) return;
      state.explorerFilter = button.dataset.type;
      $$("#explorer-filters .tab").forEach((tab) =>
        tab.classList.toggle("is-active", tab === button)
      );
      renderExplorerList();
    });

    $("#explorer-results").addEventListener("click", (event) => {
      const button = event.target.closest("[data-entity]");
      if (!button) return;
      selectEntity(button.dataset.entity, { focusGraph: true });
    });

    $("#graph-view").addEventListener("change", (event) => {
      state.graphView = event.target.value;
      state.graphFocus = null;
      loadGraph();
    });

    $("#graph-fit").addEventListener("click", () => {
      if (state.cy) state.cy.fit(undefined, 30);
    });

    $("#graph-reset").addEventListener("click", () => {
      state.graphFocus = null;
      state.explorerActive = null;
      $("#graph-view").value = "overview";
      state.graphView = "overview";
      renderExplorerList();
      loadGraph();
      $("#detail-body").innerHTML =
        '<p class="empty-state">Select a node or a search result to see its relationships.</p>';
    });

    $("#triple-form").addEventListener("submit", runTripleQuery);
    $("#nlq-form").addEventListener("submit", runNLQ);
    $("#sparql-form").addEventListener("submit", runSparql);
    $("#nlq-suggestions").addEventListener("click", (event) => {
      const button = event.target.closest("[data-question]");
      if (!button) return;
      $("#nlq-input").value = button.dataset.question;
      runNLQ(new Event("submit"));
    });
    $("#detail-body").addEventListener("click", (event) => {
      const entityButton = event.target.closest("[data-open-entity]");
      if (entityButton) {
        selectEntity(entityButton.dataset.openEntity, { focusGraph: true });
        return;
      }
      const centerButton = event.target.closest("[data-center-graph]");
      if (centerButton) {
        state.graphFocus = centerButton.dataset.centerGraph;
        loadGraph();
      }
    });
  }

  function ensureGraph() {
    if (state.cy || !window.cytoscape) {
      if (!window.cytoscape && $("#cy")) {
        $("#cy").innerHTML =
          '<p class="empty-state graph-fallback">The graph library could not be loaded. Check that frontend/vendor/cytoscape.min.js exists.</p>';
      }
      return;
    }

    state.cy = window.cytoscape({
      container: $("#cy"),
      elements: [],
      wheelSensitivity: 0.2,
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "font-size": 8,
            "font-family": "Segoe UI, system-ui, sans-serif",
            color: "#10262b",
            "text-valign": "bottom",
            "text-halign": "center",
            "text-margin-y": 5,
            "text-wrap": "wrap",
            "text-max-width": 92,
            "min-zoomed-font-size": 7,
            "background-color": "#ffffff",
            "border-width": 1.6,
            "border-color": "#0d7377",
            width: 18,
            height: 18,
            "overlay-opacity": 0,
          },
        },
        {
          selector: "node.disease",
          style: {
            width: 34,
            height: 34,
            "background-color": "#0d7377",
            "border-color": "#062f35",
            "border-width": 2,
            "font-size": 9.5,
            "font-weight": "bold",
          },
        },
        {
          selector: "node.symptom",
          style: { "background-color": "#fdf2df", "border-color": "#a5560a" },
        },
        {
          selector: "node.riskFactor",
          style: { "background-color": "#eee8fa", "border-color": "#5c3d96" },
        },
        {
          selector: "node.specialist",
          style: { "background-color": "#e4f0f9", "border-color": "#1c5d8f" },
        },
        {
          selector: "node.focus",
          style: { "border-width": 4, "border-color": "#b45309" },
        },
        {
          selector: "node:selected",
          style: { "border-width": 4, "border-color": "#12908f" },
        },
        {
          selector: "edge",
          style: {
            width: 1.1,
            "line-color": "#c3d5d1",
            "target-arrow-color": "#c3d5d1",
            "target-arrow-shape": "triangle",
            "arrow-scale": 0.6,
            "curve-style": "bezier",
            label: "data(label)",
            "font-size": 6,
            "font-family": "Segoe UI, system-ui, sans-serif",
            color: "#6a8084",
            "text-rotation": "autorotate",
            "text-background-color": "#fbfdfd",
            "text-background-opacity": 0.9,
            "text-background-padding": "1px",
            "min-zoomed-font-size": 6,
            "overlay-opacity": 0,
          },
        },
        {
          selector: "edge:selected",
          style: { width: 2.4, "line-color": "#0d7377", "target-arrow-color": "#0d7377" },
        },
      ],
      layout: { name: "preset" },
    });

    state.cy.on("tap", "node", (event) => {
      const node = event.target;
      selectEntity(node.id(), { focusGraph: false, keepGraph: true });
    });

    state.cy.on("dbltap", "node", (event) => {
      selectEntity(event.target.id(), { focusGraph: true });
    });

    loadGraph();
  }

  async function loadGraph() {
    if (!state.cy) return;
    const params = new URLSearchParams();
    if (state.graphFocus) {
      params.set("focus", state.graphFocus);
      params.set("depth", "1");
    } else {
      params.set("view", state.graphView);
    }

    $("#graph-hint").textContent = "Loading graph…";
    try {
      const data = await api(`/graph?${params.toString()}`);
      const elements = [
        ...(data.nodes || []).map((node) => ({
          group: "nodes",
          data: node.data,
          classes: node.classes || "",
        })),
        ...(data.edges || []).map((edge) => ({ group: "edges", data: edge.data })),
      ];

      state.cy.elements().remove();
      state.cy.add(elements);

      const layout =
        data.nodes.length > 40
          ? {
              name: "cose",
              animate: false,
              padding: 24,
              idealEdgeLength: 95,
              nodeRepulsion: 12000,
              gravity: 0.22,
              numIter: 700,
              randomize: true,
            }
          : {
              name: "cose",
              animate: false,
              padding: 30,
              idealEdgeLength: 80,
              nodeRepulsion: 9000,
              gravity: 0.35,
              numIter: 500,
            };

      state.cy.layout(layout).run();
      state.cy.fit(undefined, 34);

      const scope = state.graphFocus
        ? `centred on ${state.graphFocus}`
        : state.graphView === "full"
          ? "full graph, including risk factors and specialists"
          : "conditions and symptoms";
      $("#graph-hint").textContent = `Showing ${data.nodes.length} nodes and ${data.edges.length} edges (${scope}). Click a node for details; double-click to centre on it.`;
    } catch (error) {
      $("#graph-hint").textContent = error.message;
      toast(error.message, true);
    }
  }

  async function selectEntity(entityId, options = {}) {
    state.explorerActive = entityId;
    renderExplorerList();
    $("#detail-body").innerHTML = '<p class="empty-state">Loading entity…</p>';

    const knownType = (state.explorerItems.find((item) => item.id === entityId) || {}).type;
    if (options.focusGraph && knownType !== "source") {
      state.graphFocus = entityId;
    }

    if (state.cy) {
      state.cy.nodes().unselect();
      const node = state.cy.getElementById(entityId);
      if (node.length) node.select();
    }

    try {
      const detail = await api(`/entities/${encodeURIComponent(entityId)}`);
      renderEntityDetail(detail);
      if (options.focusGraph && detail.type !== "source") await loadGraph();
    } catch (error) {
      $("#detail-body").innerHTML = `<p class="empty-state">${esc(error.message)}</p>`;
    }
  }

  function entityLinkList(items) {
    if (!items || !items.length) return "<li>None recorded</li>";
    return items
      .map(
        (item) =>
          `<li><button type="button" class="text-button" data-open-entity="${esc(item.id)}">${esc(item.name)}</button></li>`
      )
      .join("");
  }

  function renderEntityDetail(detail) {
    const type = detail.type || "entity";
    const typeBadge = badge(TYPE_LABELS[type] || type, type === "disease" ? "strong" : "limited");

    let body = "";

    if (type === "disease") {
      body = `
        <div class="detail-block">
          <h4>Symptoms (${(detail.symptoms || []).length})</h4>
          <ul>${(detail.symptoms || []).map((item) => `<li>${esc(item.name)}</li>`).join("")}</ul>
        </div>
        <div class="detail-block">
          <h4>Risk factors (${(detail.risk_factors || []).length})</h4>
          <ul>${(detail.risk_factors || []).map((item) => `<li>${esc(item.name)}</li>`).join("")}</ul>
        </div>
        <div class="detail-block">
          <h4>Usual consultation route</h4>
          <ul>${(detail.consultations || []).map((item) => `<li>${esc(item.name)}<br><span class="muted specialist-note">${esc(item.note)}</span></li>`).join("")}</ul>
        </div>
        <div class="detail-block">
          <h4>Sources</h4>
          <div class="chip-row">${sourcesChips(detail.sources)}</div>
        </div>
        ${detail.note ? `<div class="detail-block"><h4>Clinical note</h4><p class="mini-note">${esc(detail.note)}</p></div>` : ""}
        ${detail.when_to_seek_care ? `<div class="detail-block"><h4>General advice on when to seek care</h4><p class="mini-note">${esc(detail.when_to_seek_care)}</p></div>` : ""}`;
    } else if (type === "symptom") {
      body = `
        <div class="detail-block">
          <h4>Linked conditions (${(detail.diseases || []).length})</h4>
          <ul>${entityLinkList(detail.diseases)}</ul>
        </div>
        <div class="detail-block">
          <h4>Scoring weight</h4>
          <p class="mini-note">${esc(detail.weight)} — more specific symptoms carry slightly more weight than very common ones.</p>
        </div>
        ${detail.emergency ? '<div class="notice notice-emergency"><strong>Red-flag symptom</strong><p>This symptom can indicate a medical emergency. Seek emergency care if it is present.</p></div>' : ""}
        <div class="detail-block">
          <h4>Also written as</h4>
          <p class="mini-note">${esc((detail.aliases || []).join(", ") || "No aliases recorded")}</p>
        </div>`;
    } else if (type === "riskFactor") {
      body = `
        <div class="detail-block">
          <h4>Associated conditions (${(detail.diseases || []).length})</h4>
          <ul>${entityLinkList(detail.diseases)}</ul>
        </div>
        <div class="detail-block">
          <h4>Important</h4>
          <p class="mini-note">A risk factor is associated with a higher chance of a condition in a population. It is not a symptom and does not establish that a person has the condition.</p>
        </div>`;
    } else if (type === "specialist") {
      body = `
        <div class="detail-block">
          <h4>Commonly evaluates (${(detail.diseases || []).length})</h4>
          <ul>${entityLinkList(detail.diseases)}</ul>
        </div>
        ${detail.note ? `<div class="detail-block"><h4>Note</h4><p class="mini-note">${esc(detail.note)}</p></div>` : ""}
        <div class="detail-block">
          <h4>Important</h4>
          <p class="mini-note">This is general information about usual care routes, not a recommendation that any particular person needs this specialist.</p>
        </div>`;
    } else if (type === "source") {
      body = `
        <div class="detail-block">
          <h4>Publisher</h4>
          <p class="mini-note">${esc(detail.publisher)}</p>
        </div>
        <div class="detail-block">
          <h4>Original page</h4>
          <p class="mini-note"><a href="${esc(detail.url)}" target="_blank" rel="noopener noreferrer">${esc(detail.url)} ↗</a></p>
          <p class="mini-note">Accessed ${esc(detail.accessed)}</p>
        </div>
        <div class="detail-block">
          <h4>Supports</h4>
          <p class="mini-note">${esc(detail.supports)}</p>
        </div>
        <div class="detail-block">
          <h4>Conditions using this source (${(detail.diseases || []).length})</h4>
          <ul>${entityLinkList(detail.diseases)}</ul>
        </div>`;
    }

    $("#detail-body").innerHTML = `
      <div class="detail-title">
        <h3>${esc(detail.name)}</h3>
        ${typeBadge}
      </div>
      <p class="detail-definition">${esc(detail.definition || "")}</p>
      ${body}
      <div class="detail-block">
        <h4>Relationships (${(detail.triples || []).length} triples)</h4>
        ${triplesTable(detail.triples)}
      </div>
      ${type !== "source" ? `<div class="detail-actions">
        <button type="button" class="btn btn-small btn-ghost" data-center-graph="${esc(detail.id)}">Centre graph on this entity</button>
      </div>` : ""}`;
  }

  async function openEntityInExplorer(entityId) {
    state.graphFocus = entityId;
    state.explorerActive = entityId;
    window.location.hash = "#explorer";
    await openExplorer();
    await selectEntity(entityId, { focusGraph: true });
  }

  /* ---------------------------------------------------------------------
     Triple query, NLQ and SPARQL
     --------------------------------------------------------------------- */
  async function runTripleQuery(event) {
    event.preventDefault();
    const output = $("#triple-output");
    const body = {
      subject: $("#triple-subject").value.trim() || null,
      predicate: $("#triple-predicate").value || null,
      object: $("#triple-object").value.trim() || null,
    };
    output.innerHTML = '<p class="empty-state">Running query…</p>';
    try {
      const data = await api("/query", { method: "POST", body: JSON.stringify(body) });
      const distinct = data.distinct_objects || [];
      output.innerHTML = `
        <p class="mini-note spaced">
          <strong>${data.count}</strong> triple(s) matched.
          ${data.message ? esc(data.message) : ""}
        </p>
        ${data.count && distinct.length && body.subject ? `<p class="mini-note">Objects: ${distinct.map((item) => esc(item.name)).join(", ")}</p>` : ""}
        ${triplesTable(data.triples)}`;
    } catch (error) {
      output.innerHTML = `<div class="notice notice-emergency"><strong>Query error</strong><p>${esc(error.message)}</p></div>`;
    }
  }

  function answerContent(answer) {
    if (!answer) return "";
    const parts = [`<p>${esc(answer.text || "")}</p>`];

    if (answer.type === "analysis") {
      const results = answer.results || [];
      parts.push(
        results.length
          ? `<ul class="mini-results">
               <li><strong>Condition</strong><span class="muted">Overlap</span></li>
               ${results
                 .map(
                   (item) => `
                 <li>
                   <button type="button" data-open-entity="${esc(item.condition_id)}">${esc(item.condition)}</button>
                   <span class="muted">${item.match_percent}% · ${esc(item.match_level)}${item.rule ? ` · ${esc(item.rule)}` : ""}</span>
                 </li>`
                 )
                 .join("")}
             </ul>
             <p class="mini-note">Open a condition to inspect its relationships, or use the Symptom Analysis page for the full explanation.</p>`
          : '<p class="mini-note">No condition shares two or more of these symptoms in this knowledge base.</p>'
      );
      if (answer.safety_alerts && answer.safety_alerts.length) {
        parts.push(
          answer.safety_alerts
            .map((alert) => `<div class="notice notice-emergency"><strong>${esc(alert.name)}</strong><p>${esc(alert.message)}</p></div>`)
            .join("")
        );
      }
    } else if (answer.type === "sources") {
      parts.push(`<div class="chip-row spaced">${sourcesChips(answer.items)}</div>`);
    } else if (answer.type === "search") {
      parts.push(
        `<ul class="mini-results">${(answer.items || [])
          .map(
            (item) => `<li><button type="button" data-open-entity="${esc(item.id)}">${esc(item.name)}</button><span class="muted">${esc(TYPE_LABELS[item.type] || item.type)}</span></li>`
          )
          .join("")}</ul>`
      );
    } else if (answer.type === "entity" && answer.entity) {
      const entity = answer.entity;
      const summary =
        entity.type === "disease"
          ? `${(entity.symptoms || []).length} symptoms · ${(entity.risk_factors || []).length} risk factors · ${(entity.consultations || []).map((item) => item.name).join(", ")}`
          : entity.type === "symptom"
            ? `${(entity.diseases || []).length} linked conditions`
            : "";
      if (summary) parts.push(`<p class="mini-note">${esc(summary)}</p>`);
    }

    if (answer.triples && answer.triples.length) {
      parts.push(triplesTable(answer.triples));
    }
    if (answer.detail_note) {
      parts.push(`<p class="mini-note">${esc(answer.detail_note)}</p>`);
    }
    return parts.join("");
  }

  async function runNLQ(event) {
    if (event && event.preventDefault) event.preventDefault();
    const input = $("#nlq-input");
    const question = input.value.trim();
    const output = $("#nlq-output");
    if (!question) {
      output.innerHTML = '<p class="empty-state">Please enter a question.</p>';
      input.focus();
      return;
    }

    output.innerHTML = '<p class="empty-state">Interpreting question…</p>';
    try {
      const data = await api("/nlq", { method: "POST", body: JSON.stringify({ question }) });
      const interpretation = data.interpretation || {};
      const chips = [
        `Intent: ${interpretation.intent_label || interpretation.intent}`,
        interpretation.disease ? `Condition: ${interpretation.disease.name}` : null,
        interpretation.symptoms && interpretation.symptoms.length
          ? `Symptoms: ${interpretation.symptoms.map((item) => item.name).join(", ")}`
          : null,
        interpretation.risk_factors && interpretation.risk_factors.length
          ? `Risk factors: ${interpretation.risk_factors.map((item) => item.name).join(", ")}`
          : null,
        interpretation.remaining_text ? `Unmatched words: ${interpretation.remaining_text}` : null,
      ]
        .filter(Boolean)
        .map((text) => `<span>${esc(text)}</span>`)
        .join("");

      output.innerHTML = `
        <div class="answer-card">
          <h3>${esc(data.answer.headline)}</h3>
          ${answerContent(data.answer)}
          <div class="interpretation">${chips}<span>Parser: deterministic, no LLM</span></div>
        </div>`;

      $$("#nlq-output [data-open-entity]").forEach((button) => {
        button.addEventListener("click", () => openEntityInExplorer(button.dataset.openEntity));
      });

      if (data.suggested_questions && !state.nlqSuggestionsRendered) {
        state.nlqSuggestionsRendered = true;
        $("#nlq-suggestions").innerHTML = data.suggested_questions
          .map(
            (item) => `<button type="button" data-question="${esc(item)}">${esc(item)}</button>`
          )
          .join("");
      }
    } catch (error) {
      output.innerHTML = `<div class="notice notice-emergency"><strong>Question could not be answered</strong><p>${esc(error.message)}</p></div>`;
    }
  }

  async function runSparql(event) {
    event.preventDefault();
    const query = $("#sparql-input").value.trim();
    const output = $("#sparql-output");
    if (!query) return;
    output.innerHTML = '<p class="empty-state">Running SPARQL query…</p>';
    try {
      const data = await api("/sparql", { method: "POST", body: JSON.stringify({ query }) });
      if (data.query_type === "ASK") {
        output.innerHTML = `<p class="mini-note spaced"><strong>ASK result:</strong> ${data.boolean}</p>`;
        return;
      }
      const rows = data.rows || [];
      if (!rows.length) {
        output.innerHTML = '<p class="mini-note spaced">The query returned no rows.</p>';
        return;
      }
      const vars = data.variables || Object.keys(rows[0]);
      output.innerHTML = `
        <p class="mini-note spaced">${rows.length} row(s)${data.row_count >= data.limit ? ` (limited to ${data.limit})` : ""}.</p>
        <div class="table-wrap">
          <table>
            <thead><tr>${vars.map((name) => `<th scope="col">${esc(name)}</th>`).join("")}</tr></thead>
            <tbody>
              ${rows
                .map(
                  (row) =>
                    `<tr>${vars.map((name) => `<td>${esc(row[name] ?? "")}</td>`).join("")}</tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;
    } catch (error) {
      output.innerHTML = `<div class="notice notice-emergency"><strong>SPARQL error</strong><p>${esc(error.message)}</p></div>`;
    }
  }

  /* ---------------------------------------------------------------------
     Rules page
     --------------------------------------------------------------------- */
  function renderRules() {
    const container = $("#rules-list");
    if (!state.rules.length) {
      container.innerHTML = '<p class="empty-state">No rules are available.</p>';
      return;
    }

    const rules = state.rules.filter(
      (rule) => state.ruleFilter === "all" || rule.strength === state.ruleFilter
    );

    $("#rule-count").textContent = `Showing ${rules.length} of ${state.rules.length} rules`;

    container.innerHTML = rules
      .map((rule) => {
        const [ifPart, thenPart = ""] = String(rule.statement || "").split(" THEN ");
        return `
          <article class="rule-card">
            <div class="rule-card-head">
              <span class="rule-id">${esc(rule.id)}</span>
              ${badge(`${rule.strength} strength`, rule.strength === "high" ? "high" : rule.strength === "low" ? "low" : "moderate")}
            </div>
            <h3 class="rule-name">${esc(rule.name)}</h3>
            <div class="rule-box">
              <span class="rule-if"><span class="rule-keyword">IF</span>${esc(ifPart.replace(/^IF\s+/, ""))}</span>
              <span class="rule-then"><span class="rule-keyword">THEN</span><span class="rule-then-text">${esc(thenPart)}</span></span>
            </div>
            <p class="tiny">${esc(rule.rationale)}</p>
            ${rule.caution ? `<p class="tiny rule-caution"><strong>Caution:</strong> ${esc(rule.caution)}</p>` : ""}
            <p class="tiny">Target: <button type="button" class="text-button" data-open-entity="${esc(rule.target)}">${esc(rule.target_name)}</button> · adds ${Math.round(rule.bonus * 100)} points of rule support</p>
          </article>`;
      })
      .join("");

    $$("#rules-list [data-open-entity]").forEach((button) => {
      button.addEventListener("click", () => openEntityInExplorer(button.dataset.openEntity));
    });
  }

  function renderSafetyRules() {
    const container = $("#safety-rules-list");
    if (!state.safetyRules.length) {
      container.innerHTML = '<p class="empty-state">No safety rules are available.</p>';
      return;
    }
    container.innerHTML = state.safetyRules
      .map((rule) => {
        const conditions = [...(rule.if_all || []), ...(rule.if_any || [])]
          .map((item) => item.name)
          .join(", ");
        return `
          <article class="safety-rule level-${esc(rule.level)}">
            <div class="rule-card-head">
              <span class="rule-id">${esc(rule.id)}</span>
              ${badge(rule.level, rule.level === "emergency" ? "emergency" : rule.level === "urgent" ? "urgent" : "caution")}
            </div>
            <h3>${esc(rule.name)}</h3>
            <p>${esc(rule.message)}</p>
            <p class="mini-note"><strong>Triggered by:</strong> ${esc(conditions)}</p>
            <div class="chip-row spaced">${sourcesChips(rule.sources)}</div>
          </article>`;
      })
      .join("");
  }

  function bindRules() {
    $("#rule-filters").addEventListener("click", (event) => {
      const button = event.target.closest("[data-strength]");
      if (!button) return;
      state.ruleFilter = button.dataset.strength;
      $$("#rule-filters .tab").forEach((tab) =>
        tab.classList.toggle("is-active", tab === button)
      );
      renderRules();
    });
  }

  /* ---------------------------------------------------------------------
     Sources page
     --------------------------------------------------------------------- */
  function renderSources() {
    if (!state.sources.length) {
      $("#sources-list").innerHTML = '<p class="empty-state">No sources are available.</p>';
      return;
    }

    const publishers = [...new Set(state.sources.map((source) => source.publisher))];
    $("#sources-summary").innerHTML = [
      `${state.sources.length} public medical sources`,
      ...publishers.map((publisher) => publisher.split("(")[0].trim()),
      `All accessed ${state.sources[0].accessed}`,
    ]
      .map((text) => `<span>${esc(text)}</span>`)
      .join("");

    $("#sources-list").innerHTML = state.sources
      .map(
        (source) => `
        <article class="source-card">
          <span class="source-publisher">${esc(source.publisher)}</span>
          <h3>${esc(source.name)}</h3>
          <p>${esc(source.supports)}</p>
          <a class="source-link" href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">
            ${esc(source.url)} ↗
          </a>
          <span class="source-accessed">Accessed ${esc(source.accessed)}</span>
        </article>`
      )
      .join("");
  }

  /* ---------------------------------------------------------------------
     Boot
     --------------------------------------------------------------------- */
  async function loadData() {
    try {
      const [meta, symptoms, riskFactors, demos, rules, safetyRules, sources] = await Promise.all([
        api("/meta"),
        api("/symptoms"),
        api("/risk-factors"),
        api("/demo-cases"),
        api("/rules"),
        api("/safety-rules"),
        api("/sources"),
      ]);
      state.meta = meta;
      state.symptoms = symptoms;
      state.riskFactors = riskFactors;
      state.demos = demos;
      state.rules = rules;
      state.safetyRules = safetyRules;
      state.sources = sources;

      renderStats();
      renderQuickSymptoms();
      renderRiskFactors();
      renderSelectedSymptoms();
      renderSelectedRiskFactors();
      renderDemos();
      renderRules();
      renderSafetyRules();
      renderSources();
    } catch (error) {
      state.bootError = error;
      $("#stats-grid").innerHTML = `
        <div class="stat-card is-wide">
          <span class="stat-label">Knowledge base unavailable</span>
          <p class="stat-message">
            ${esc(error.message)}
          </p>
          <p class="mini-note">Start the backend with
            <code>uvicorn backend.main:app --reload</code> and reload this page.
          </p>
        </div>`;
      $("#demo-grid").innerHTML = '<p class="empty-state">Demonstration cases are unavailable while the backend is offline.</p>';
      $("#quick-symptoms").innerHTML = '<p class="empty-state">Symptoms are unavailable while the backend is offline.</p>';
      $("#rules-list").innerHTML = '<p class="empty-state">Rules are unavailable while the backend is offline.</p>';
      $("#sources-list").innerHTML = '<p class="empty-state">Sources are unavailable while the backend is offline.</p>';
      toast(error.message, true);
    }
  }

  function bindStaticHandlers() {
    // Global delegation for condition links rendered in results and answers.
    document.addEventListener("click", (event) => {
      const button = event.target.closest("[data-entity-detail]");
      if (button && !event.target.closest("#results-body")) {
        openEntityInExplorer(button.dataset.entityDetail);
      }
    });
  }

  function init() {
    bindNavigation();
    bindPicker();
    bindDemos();
    bindExplorer();
    bindRules();
    bindStaticHandlers();
    window.addEventListener("hashchange", route);
    window.addEventListener("resize", debounce(() => state.cy && state.cy.resize(), 150));
    loadData();
    route();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
