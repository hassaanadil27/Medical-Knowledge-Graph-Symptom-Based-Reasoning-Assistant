# Medical Knowledge Graph and Symptom-Based Reasoning Assistant

**Group 3**
- Awais Khan
- M Hassaan Adil

> **Educational Prototype — Not a Diagnostic Tool**
>
> This system provides educational information based on a structured knowledge base. It does
> not provide a medical diagnosis or replace professional medical advice. Users should consult
> a qualified healthcare professional for medical concerns.

---

## 1. Overview

This project is a complete, locally runnable educational decision-support prototype. It stores
medical knowledge as an **RDF knowledge graph**, compares user-selected symptoms with the
symptom profiles in that graph using **transparent rule-based reasoning**, and explains every
result with the facts, rules, score components and public medical sources behind it.

The central idea is deliberately simple:

```text
Medical facts → Knowledge Graph → Logical Rules → Symptom Matching → Explainable Results
```

The system demonstrates five things:

1. **Knowledge representation** — medical relationships written as subject–predicate–object triples.
2. **Graph-based querying** — triple-pattern queries, SPARQL, and an interactive graph explorer.
3. **Logical reasoning** — 22 named IF/THEN rules stored in a separate data file.
4. **Explainability** — each result shows supporting triples, the rule that fired, a score
   breakdown and provenance.
5. **Responsible use of medical information** — explicit safety language, no diagnosis, no
   prescriptions, no personal data collection.

### What it is not

- It is **not** a diagnostic system, medical device or doctor replacement.
- It is **not** powered by a generative AI model. There is no LLM in the reasoning path.
- It does **not** claim diagnostic accuracy, clinical validation or "AI doctor" capability.
- It does **not** collect names, phone numbers, emails, addresses or medical record numbers.

---

## 2. Problem Statement

Medical information is complex and fragmented. Symptoms overlap between conditions, risk
factors are often misunderstood as symptoms, and the relationship between a symptom and the
appropriate care route is not obvious to non-specialists. A person searching online may find
long lists of possibilities with no explanation of how those possibilities were produced.

At the same time, many "symptom checker" websites present a single answer with little
transparency. For a university project, the interesting engineering question is not "can we
guess a disease?" but:

> Can we represent medical relationships clearly, reason over them with readable rules, and
> show the user exactly why a result appeared — while making the limits of the system obvious?

---

## 3. Proposed Solution

The project separates medical knowledge from reasoning and presentation:

- **Authored data** in readable JSON files (`data/`) with a source id for every condition.
- A **generation script** that turns the authored data into a valid RDF/Turtle graph.
- A **FastAPI backend** that loads the graph with RDFLib and exposes typed query and reasoning
  services.
- A **rule engine** that evaluates named IF/THEN patterns and scores knowledge-base overlap.
- An **explanation service** that produces plain-language, non-diagnostic explanations.
- A **vanilla JavaScript frontend** with an accessible symptom picker, result cards, an
  interactive Cytoscape.js graph, triple queries, a deterministic natural-language box and a
  read-only SPARQL panel.

Every medical relationship in the graph is traceable to a public source page from the NHS, WHO
or MedlinePlus (NIH). The reasoning engine may derive a ranking from those facts, but it never
presents the derived result as medically confirmed.

---

## 4. Objectives

- Build a medical knowledge graph of common conditions, symptoms, risk factors, consultation
  routes and sources.
- Represent every medical relationship as a structured RDF triple.
- Implement transparent rule-based reasoning in Python with no opaque model.
- Allow symptom-based analysis and ranking with clearly labelled match levels.
- Explain each result with supporting facts, the applied rule, a score breakdown and sources.
- Provide provenance for every condition and display clickable source links in the UI.
- Visualise and explore the graph interactively.
- Demonstrate responsible decision support: safety messaging, privacy and honest limitations.
- Provide automated tests and a data-quality validator so the project can be checked and
  defended in a viva.

---

## 5. Features

| Area | What is implemented |
|---|---|
| Knowledge graph | 20 conditions, 66 symptoms, 41 risk factors, 11 specialists, 29 sources, 1,720 RDF triples (627 medical relationships) |
| Reasoning | 22 named rules (`R-01` … `R-22`), 5 safety rules (`SA-01` … `SA-05`) |
| Matching | Weighted symptom-profile coverage, input coverage, rule support, small risk-factor bonus |
| Explainability | Supporting triples, rule box, "why this result appeared", score breakdown table |
| Provenance | `Disease → hasSource → Source` triples, clickable source cards, access dates |
| Exploration | Entity search, filter tabs, interactive graph, triple-pattern query, SPARQL, deterministic NLQ |
| Safety | Emergency advisories, red-flag symptom warnings, "not a diagnosis" language everywhere |
| Privacy | No PII fields, no database, no analytics, no cookies |
| Accessibility | Keyboard-navigable picker, skip link, ARIA labels, focus styles, reduced-motion support |
| Responsiveness | Desktop, tablet and mobile layouts |
| Testing | 83 pytest tests across knowledge graph, reasoning and API |
| Data quality | `validate_knowledge_base.py` with optional live URL checking |

---

## 6. Technologies

| Layer | Technology | Why |
|---|---|---|
| Language | Python 3.11+ (developed on 3.14) | Clear, readable, widely taught |
| API | FastAPI | Typed request models, automatic `/docs`, small codebase |
| Server | Uvicorn | Simple local ASGI server |
| Knowledge graph | RDFLib + RDF/Turtle | Real RDF triples, SPARQL support, no database server needed |
| Validation models | Pydantic v2 | Input limits and friendly validation errors |
| Frontend | HTML, CSS, vanilla JavaScript | No build step, easy to demonstrate and explain |
| Graph visualisation | Cytoscape.js (vendored locally) | Interactive graph without a CDN dependency at runtime |
| Testing | pytest + httpx/TestClient | Standard, understandable test stack |

No paid services, API keys, cloud accounts or external AI models are required.

---

## 7. Architecture

```mermaid
flowchart TD
    A[Public medical sources<br/>NHS · WHO · MedlinePlus] --> B[Authored JSON data<br/>data/*.json]
    B --> C[build_kg.py<br/>generates RDF/Turtle]
    C --> D[(Medical knowledge graph<br/>medical_knowledge.ttl)]
    D --> E[Graph loader<br/>RDFLib typed access]
    D --> F[Query service<br/>triples · SPARQL · graph]
    E --> G[Rule set<br/>R-01 … R-22 · SA-01 … SA-05]
    G --> H[Reasoning engine<br/>matching · scoring]
    H --> I[Explanation service<br/>facts · rule · why]
    F --> J[FastAPI REST API]
    I --> J
    J --> K[Web interface<br/>HTML · CSS · JavaScript]
    J --> L[Question parser<br/>deterministic, no LLM]
    K --> M[Cytoscape.js graph]
```

### Request flow for symptom analysis

```text
User selects symptoms
        ↓
POST /api/analyze
        ↓
Input validation (Pydantic)
        ↓
Resolve names/aliases → canonical symptom ids
        ↓
Evaluate safety rules (SA-01 … SA-05)
        ↓
Evaluate reasoning rules → best rule per condition
        ↓
Score every condition with ≥1 matching symptom
        ↓
Rank, label (strong / moderate / limited / weak) and explain
        ↓
JSON response rendered as result cards
        ↓
User sees facts, rule, score breakdown, sources and safety advice
```

---

## 8. Project Structure

```text
medical-kg-assistant/
│
├── backend/
│   ├── __init__.py
│   ├── config.py                  # paths, safety text, scoring weights, thresholds
│   ├── dependencies.py            # service container + FastAPI dependency
│   ├── main.py                    # FastAPI app, static frontend, error handlers
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py              # all REST endpoints
│   ├── knowledge_graph/
│   │   ├── __init__.py
│   │   ├── graph_loader.py        # RDFLib loader, typed entities, triple/graph queries
│   │   └── medical_knowledge.ttl  # generated RDF graph (1,720 triples)
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py             # Pydantic request/response models
│   ├── reasoning/
│   │   ├── __init__.py
│   │   ├── rules.py               # rule loading, validation, firing, safety rules
│   │   └── reasoning_engine.py    # scoring, match levels, result assembly
│   └── services/
│       ├── __init__.py
│       ├── explanation_service.py # plain-language, non-diagnostic explanations
│       ├── nlp_service.py         # deterministic question parser
│       └── query_service.py       # entity lists, triples, graph, SPARQL, demos
│
├── frontend/
│   ├── index.html                 # all views (home, analysis, explorer, rules, sources, about)
│   ├── style.css                  # design system, responsive layout, print and motion support
│   ├── app.js                     # routing, picker, results, graph, queries
│   └── vendor/
│       └── cytoscape.min.js       # vendored graph library (no CDN at runtime)
│
├── data/
│   ├── diseases.json              # 20 conditions with symptoms, risks, consultations, sources
│   ├── symptoms.json              # 66 symptoms with definitions, weights and aliases
│   ├── risk_factors.json          # 41 risk factors with definitions
│   ├── specialists.json           # 11 consultation specialties
│   ├── sources.json               # 29 public medical sources with URLs and access dates
│   ├── rules.json                 # 22 reasoning rules
│   ├── safety_rules.json          # 5 emergency/urgency advisory rules
│   └── demo_cases.json            # 5 prepared demonstration cases
│
├── scripts/
│   └── build_kg.py                # JSON → RDF/Turtle generator with round-trip check
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_knowledge_graph.py
│   ├── test_reasoning.py
│   └── test_api.py
│
├── validate_knowledge_base.py     # data-quality validator (optional live URL checks)
├── requirements.txt
├── pytest.ini
├── README.md
├── PROJECT_REPORT.md
├── VIVA_PREPARATION.md
└── .gitignore
```

---

## 9. Installation

These commands assume you are in the folder that contains `medical-kg-assistant/`.
Python 3.11 or newer is required.

### Windows (PowerShell)

```powershell
cd medical-kg-assistant
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks script activation, either run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

or activate with the Command Prompt instead:

```cmd
venv\Scripts\activate.bat
```

### Linux / macOS

```bash
cd medical-kg-assistant
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Check the knowledge base (optional but recommended)

```bash
python validate_knowledge_base.py
```

Expected result:

```text
Knowledge Base Validation
-------------------------
Diseases:             20  OK
Symptoms:             66  OK
Risk factors:         41  OK
Specialists:          11  OK
Reasoning rules:      22  OK
Safety rules:          5  OK
Demo cases:            5  OK
Sources:              29  OK
RDF triples:        1720  OK
Medical relations:    627  OK

Validation successful. No errors found.
```

To also request every source URL (needs internet; some publishers block automated requests):

```bash
python validate_knowledge_base.py --check-urls
```

---

## 10. Running the Project

From `medical-kg-assistant/`:

```bash
uvicorn backend.main:app --reload
```

Then open:

- **Application:** <http://127.0.0.1:8000/>
- **Interactive API documentation:** <http://127.0.0.1:8000/docs>
- **Health check:** <http://127.0.0.1:8000/api/health>

The frontend is served by FastAPI from the same origin, so no separate frontend server is
needed. The backend must be running before the page can load data.

> **Note:** Opening `frontend/index.html` directly with `file://` also works, because the
> frontend falls back to `http://127.0.0.1:8000/api` and the API enables CORS. Serving through
> FastAPI is still the recommended way to run the demo.

### Regenerating the knowledge graph

The Turtle file is generated. If you edit any file in `data/`, rebuild the graph:

```bash
python scripts/build_kg.py
```

The script re-parses the generated file with RDFLib before reporting success, so a syntax error
cannot be committed silently.

### Running the tests

```bash
python -m pytest -q
```

Expected result:

```text
83 passed
```

---

## 11. Usage

1. **Read the introduction.** The home page states the purpose, the safety disclaimer and the
   dynamically calculated knowledge-base statistics.
2. **Try a demo.** Use one of the five prepared cases:

   | Demo | Symptoms | What it shows |
   |---|---|---|
   | 1 — Flu-like | Fever, cough, body aches, fatigue | R-01 and a strong influenza match |
   | 2 — Respiratory | Wheezing, shortness of breath | R-02 and an asthma match |
   | 3 — Urinary | Burning urination, frequent urination | R-03 and a UTI match |
   | 4 — Headache | Headache, light sensitivity, nausea | R-07 and a migraine match |
   | 5 — Tropical travel | High fever, eye pain, joint pain, rash + mosquito/travel risk factors | Dengue match plus a small risk-factor bonus |

3. **Select symptoms manually.** Search by name or common wording, use the quick chips, or add
   optional risk factors. Selected symptoms can be removed individually or all at once.
4. **Analyse.** Press **Analyze symptoms**. Empty input produces the friendly message
   "Please select at least one symptom before analysis."
5. **Read the result.** Each card shows the condition, match level, overlap percentage,
   matching symptoms, other recorded symptoms (explicitly **not** treated as absent), risk
   factors, usual consultation route and sources.
6. **Inspect the reasoning.** Expand:
   - **Supporting medical facts (RDF triples)** — the exact triples behind the result.
   - **Reasoning rule applied** — the IF/THEN rule, what satisfied it and what was not reported.
   - **How the score was calculated** — the transparent component breakdown.
   - **General advice on when to seek care** — educational guidance and a clinical note.
7. **Explore the graph.** The Graph Explorer lets you search or filter entities, click graph
   nodes, inspect triples and centre the graph on an entity.
8. **Query triples.** Enter a subject, relationship and/or object; leave fields empty or use
   `?` as a wildcard.
9. **Ask a question.** The deterministic question parser handles patterns such as:
   - "Which conditions are associated with fever and cough?"
   - "What are the symptoms of influenza?"
   - "Who usually evaluates asthma?"
   - "What are the risk factors for dengue?"
   - "What is the source for diabetes?"
10. **Run SPARQL.** The advanced panel accepts read-only `SELECT` and `ASK` queries; prefixes
    `med:`, `rdfs:`, `rdf:` and `owl:` are added automatically.
11. **Review the rules and sources.** The Reasoning Rules page lists every rule and safety
    advisory; the Sources page lists every public source with its URL and access date.

---

## 12. The Knowledge Graph

### 12.1 Entities

| Entity type | Count | Example ids |
|---|---|---|
| Disease | 20 | `influenza`, `asthma`, `uti`, `dengue` |
| Symptom | 66 | `fever`, `wheezing`, `burning-urination` |
| Risk factor | 41 | `smoking`, `mosquito-exposure`, `pregnancy` |
| Specialist | 11 | `general-practitioner`, `pulmonologist` |
| Source | 29 | `src-nhs-flu`, `src-who-dengue` |

### 12.2 Relationships

| Predicate | Direction | Meaning |
|---|---|---|
| `hasSymptom` | Disease → Symptom | Symptom recorded for the condition |
| `hasRiskFactor` | Disease → RiskFactor | Risk factor associated with the condition |
| `recommendedConsultation` | Disease → Specialist | Usual educational care route |
| `hasSource` | Disease → Source | Provenance for the condition's relationships |
| `mayIndicate` | Symptom → Disease | Derived inverse of `hasSymptom` |
| `increasesRiskOf` | RiskFactor → Disease | Derived inverse of `hasRiskFactor` |
| `commonlyEvaluates` | Specialist → Disease | Derived inverse of `recommendedConsultation` |

### 12.3 Triple examples

```turtle
med:Influenza a med:Disease ;
    rdfs:label "Influenza (Flu)" ;
    med:hasSymptom med:fever, med:cough, med:body-aches ;
    med:hasRiskFactor med:close-contact-infected ;
    med:recommendedConsultation med:general-practitioner ;
    med:hasSource med:src-nhs-flu .

med:fever a med:Symptom ;
    rdfs:label "Fever" ;
    med:mayIndicate med:influenza, med:covid-19, med:pneumonia .
```

Read as a table:

| Subject | Relationship | Object |
|---|---|---|
| Influenza | hasSymptom | Fever |
| Influenza | hasSymptom | Cough |
| Influenza | hasSymptom | Body Aches |
| Influenza | hasRiskFactor | Close Contact with an Infected Person |
| Influenza | recommendedConsultation | General Practitioner |
| Influenza | hasSource | NHS — Flu |

### 12.4 Why JSON is the authoring format

The JSON files are the single authoring source because they are easy for students to read,
review and edit. `scripts/build_kg.py` converts them into Turtle and creates the inverse
relations mechanically. This guarantees the UI, the reasoning engine and the exported graph all
describe the same facts, and the generated file can be validated by re-parsing it.

### 12.5 Provenance model

Every condition stores `sources` in JSON, which becomes `hasSource` triples in Turtle. The
sources themselves are entities with `publisher`, `url`, `accessed` and `supports` properties.
The UI shows clickable source chips on every result card, a full Sources page, and a "what does
this support" description for each link.

---

## 13. Reasoning Engine

### 13.1 Rules

Rules are stored in `data/rules.json` and validated against the knowledge graph at startup. A
rule looks like this:

```json
{
  "id": "R-01",
  "name": "Influenza — classic flu-like triad",
  "conditions": ["fever", "cough", "body-aches"],
  "min_conditions": 3,
  "target": "influenza",
  "strength": "high",
  "bonus": 0.15,
  "rationale": "Fever with cough and general body aches is a commonly described flu-like pattern..."
}
```

The UI renders it as:

```text
R-01
IF Fever AND Cough AND Body Aches
THEN Influenza may be consistent with the reported symptoms.
```

Rules never say "you have X". They add an explicit, bounded amount of support to a condition
and provide the explanation shown to the user. Flexible rules use `min_conditions` (for
example, R-21 is "2 of 3"). Low-strength teaching rules (R-14, R-21, R-22) deliberately
demonstrate weak evidence.

### 13.2 Matching and scoring

For each condition with at least one matched symptom:

```text
score = 0.50 × weighted symptom-profile coverage
      + 0.35 × share of the user's selected symptoms explained
      + rule support
      + risk-factor bonus
```

| Component | Weight | Meaning |
|---|---|---|
| Symptom-profile coverage | 50% | Weighted share of the condition's recorded symptoms that were reported |
| Selected-symptom coverage | 35% | Share of the user's selected symptoms this condition can explain |
| Rule support | up to 15% | 0.15 high-strength rule, 0.12 moderate, 0.05–0.08 low, 0.075 when no rule fired but ≥2 symptoms match |
| Risk-factor bonus | up to 5% | 0.025 per reported risk factor linked to the condition |

Symptom weights are modest (1.0–2.0) and give slightly more influence to specific symptoms
such as wheezing or burning urination than to very common ones such as headache.

### 13.3 Match levels

| Level | Requirement |
|---|---|
| Strong knowledge-base match | ≥ 2 matched symptoms and score ≥ 62% |
| Moderate knowledge-base match | ≥ 2 matched symptoms and score ≥ 42% |
| Limited knowledge-base match | ≥ 2 matched symptoms, or a named rule fired |
| Single-symptom overlap | Exactly 1 matched symptom, listed separately as weak |

The percentage is explicitly labelled **"Knowledge-base symptom match"** and the UI states:

> This percentage represents overlap between the entered symptoms and symptoms represented in
> the educational knowledge graph. It is NOT a probability that the user has the condition.

### 13.4 Missing information

The engine distinguishes:

- **Reported symptoms** — explicitly selected by the user.
- **Other recorded symptoms** — present in the condition's profile but not selected.
- **Unknown symptoms** — not represented in the knowledge base at all.

Unreported symptoms are listed for information only and are never described as absent.

### 13.5 Safety rules

Five advisory rules run on every analysis:

| Rule | Trigger | Level |
|---|---|---|
| SA-01 | Bluish lips/face, confusion or fainting | Emergency |
| SA-02 | Chest pain **and** shortness of breath | Emergency |
| SA-03 | Bleeding gums or nosebleeds | Urgent |
| SA-04 | Blood in stool **and** fever | Urgent |
| SA-05 | Shortness of breath or rapid breathing | Caution |

They display general safety guidance. They do not diagnose, triage individuals or provide
personalised emergency advice.

---

## 14. REST API

All endpoints are under `/api`. Interactive documentation is available at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health and triple count |
| GET | `/api/meta` | Title, stats, disclaimer, matching method |
| GET | `/api/stats` | Knowledge-base statistics |
| GET | `/api/disclaimer` | Safety, privacy and emergency text |
| GET | `/api/diseases` | All conditions |
| GET | `/api/diseases/{id}` | Condition with symptoms, risks, consultations, sources, triples |
| GET | `/api/diseases/{id}/symptoms` | Symptoms and `hasSymptom` triples |
| GET | `/api/diseases/{id}/risk-factors` | Risk factors and triples |
| GET | `/api/diseases/{id}/consultations` | Usual consultation routes |
| GET | `/api/diseases/{id}/triples` | All supporting triples |
| GET | `/api/symptoms` | All symptoms with weights and aliases |
| GET | `/api/symptoms/{id}` | Symptom detail and linked conditions |
| GET | `/api/symptoms/{id}/diseases` | Conditions linked to a symptom |
| GET | `/api/risk-factors` | All risk factors |
| GET | `/api/specialists` | All consultation specialties |
| GET | `/api/rules` | All reasoning rules with statements |
| GET | `/api/safety-rules` | All safety advisories |
| GET | `/api/sources` | All public sources |
| GET | `/api/demo-cases` | Demonstration cases |
| GET | `/api/search?q=` | Entity search |
| GET | `/api/entities/{id}` | Detail for any entity |
| GET | `/api/graph?focus=&view=&depth=` | Cytoscape elements |
| POST | `/api/query` | Triple-pattern query |
| POST | `/api/nlq` | Deterministic natural-language question |
| POST | `/api/sparql` | Read-only SPARQL SELECT/ASK |
| POST | `/api/analyze` | Symptom analysis |

### Example analysis

Request:

```json
POST /api/analyze
{
  "symptoms": ["fever", "cough", "body aches"],
  "risk_factors": []
}
```

Response (trimmed):

```json
{
  "results": [
    {
      "rank": 1,
      "condition": "Influenza (Flu)",
      "condition_id": "influenza",
      "match_level": "Strong knowledge-base match",
      "match_level_key": "strong",
      "match_score": 0.7177,
      "match_percent": 72,
      "matched_symptoms": [
        { "id": "body-aches", "name": "Body Aches" },
        { "id": "fever", "name": "Fever" },
        { "id": "cough", "name": "Cough" }
      ],
      "rule": {
        "id": "R-01",
        "statement": "IF Fever AND Cough AND Body Aches THEN Influenza (Flu) may be consistent with the reported symptoms."
      },
      "supporting_facts": [
        {
          "subject": "Influenza (Flu)",
          "predicate": "hasSymptom",
          "object": "Body Aches"
        }
      ],
      "sources": [
        {
          "publisher": "NHS (UK National Health Service)",
          "url": "https://www.nhs.uk/conditions/flu/"
        }
      ]
    }
  ],
  "safety_alerts": [],
  "unknown_symptoms": [],
  "summary_text": "3 condition(s) share at least two of the selected symptoms...",
  "disclaimer": {
    "title": "Educational Prototype — Not a Diagnostic Tool"
  }
}
```

### Example triple query

```json
POST /api/query
{ "subject": "Influenza", "predicate": "hasSymptom", "object": null }
```

Returns every `hasSymptom` triple whose subject is Influenza (Fever, Cough, Body Aches, and so
on).

### Error behaviour

- No symptoms: `400` with "Please select at least one symptom before analysis."
- Unknown symptom: `200` with the symptom listed in `unknown_symptoms` and a UI notice.
- Unknown entity: `404` with a friendly "not represented in the knowledge base" message.
- Invalid input: `422` with a cleaned, human-readable message.
- Unexpected server error: `500` with a generic message; the traceback is logged for the
  developer but never shown to the user.

---

## 15. Safety, Privacy and Responsible Use

### Safety statement shown in the UI

> **Educational Prototype — Not a Diagnostic Tool**
>
> This system provides educational information based on a structured knowledge base. It does
> not provide a medical diagnosis or replace professional medical advice. Users should consult
> a qualified healthcare professional for medical concerns.

> Symptoms can have many causes, and this prototype cannot determine the cause of symptoms or
> provide a diagnosis.

> Seek professional medical care for persistent, severe, worsening, or concerning symptoms.

> If someone has severe difficulty breathing, severe chest pain, loss of consciousness, or
> another medical emergency, seek emergency medical care immediately.

### Language rules followed in code and data

The project avoids definitive diagnostic phrasing such as "you have", "you are suffering from"
or "confirmed diagnosis". Results are described as conditions that "may be consistent with" or
"share some of" the reported symptoms. A test enforces this for generated result text.

### Privacy

- No name, phone, email, address or medical record number is requested.
- No database, no analytics, no cookies, no third-party scripts.
- Symptom selections are sent to the local backend in memory and used once to compute a
  response. They are not written to an application log or persisted.
- Closing or reloading the page clears the selection.

### Scope limits stated to the user

- Limited knowledge base (20 conditions).
- Simplified rules that do not model severity, duration, age or full clinical context.
- Symptom overlap means several conditions can match.
- No physical examination, laboratory tests or imaging.
- No patient history beyond the selected inputs.
- Missing information is not negative information.
- No clinical validation; the prototype has not been reviewed by clinicians.

---

## 16. Data Sources

The knowledge base uses public pages from:

- **NHS** (UK National Health Service) — condition pages for common illnesses.
- **WHO** (World Health Organization) — dengue and malaria fact sheets.
- **MedlinePlus** (US National Library of Medicine, NIH) — influenza, COVID-19, pneumonia,
  diabetes, high blood pressure and fever.

Every source is stored with a publisher, URL, access date (`2026-11-18`) and a short statement
of what it supports. All URLs were checked manually and through the validator. CDC pages were
excluded because their servers returned HTTP 403 to automated requests during development;
NHS, WHO and MedlinePlus pages returned 200.

The prototype is not endorsed by these organisations. The mappings from source pages to triples
were made by the project authors for educational purposes.

---

## 17. Validation and Testing

### Data-quality validator

```bash
python validate_knowledge_base.py
```

It checks:

- JSON files parse and ids are unique across entity types.
- Every disease has a name, definition, symptoms, consultations, sources and care guidance.
- Every symptom has a definition, a valid weight and at least one linked disease.
- Every risk factor and specialist is used by at least one condition.
- Every relationship points to an existing entity.
- Every rule targets a real condition and references real symptoms.
- Safety rules reference real symptoms and have valid levels.
- The generated Turtle graph matches the authored JSON counts and links.
- There are no duplicate RDF triples.
- Source URLs are HTTPS and have access dates.
- With `--check-urls`, source pages are requested and unreachable links are reported.

### Automated tests

```bash
python -m pytest -q
```

83 tests cover:

- **Knowledge graph:** Turtle parses, entity counts, every disease has symptoms and sources,
  inverse relations are consistent, aliases resolve, triple queries work, graph elements have
  the expected shape, unknown entities return `None`.
- **Reasoning:** flu, asthma, UTI, migraine, GERD, diabetes, tonsillitis and cold patterns;
  supporting facts are real triples; scores are bounded; single symptoms are weak, not matches;
  empty and unknown input are handled; risk-factor bonus is bounded; safety alerts fire;
  rules do not fire below their minimum; results are deterministic; no definitive-diagnosis
  language.
- **API:** health, metadata, disease/symptom/risk/specialist lists, details, subresources,
  404s, rules, sources, demos, analysis happy path, empty input, unknown symptoms, request
  limits, triple queries, NLQ, SPARQL SELECT/ASK, write rejection, malformed SPARQL, graph
  endpoints, search, entity details, statistics, frontend disclaimer and no traceback leakage.

---

## 18. Demonstration Script (5 minutes)

1. **Home page** — read the disclaimer and point out the dynamically calculated counts.
2. **Demo 1** — click the flu-like card. Show Influenza at a strong match, R-01, the triples,
   the score breakdown and the NHS sources.
3. **Demo 2** — click the respiratory card. Show Asthma and R-02; explain that the same
   symptoms can occur in other lung conditions.
4. **Demo 3** — click the urinary card. Show the UTI match and R-03.
5. **Safety** — select "Chest Pain" and "Shortness of Breath" manually and show the SA-02
   emergency advisory.
6. **Explorer** — search "Influenza", click the node, show its details, then run the triple
   query `Influenza → hasSymptom → ?`.
7. **Question box** — ask "Which conditions are associated with fever and cough?" and point
   out the displayed interpretation (intent, entities, "no LLM").
8. **Rules page** — show that rules live in a separate data file, including the deliberately
   low-strength teaching rule R-14.
9. **Sources page** — open an NHS or WHO link to show real provenance.
10. **Validation and tests** — run the validator and pytest to show the project is checked.

---

## 19. Limitations

- **Small knowledge base.** Twenty conditions cannot represent general medicine.
- **Simplified rules.** Rules check symptom patterns only. They do not model severity,
  duration, age, medications, pregnancy status or comorbidities (beyond optional risk factors).
- **Symptom overlap.** Different conditions legitimately share symptoms, so multiple matches
  are expected.
- **No clinical data.** There is no examination, laboratory result, imaging or full history.
- **No probability claim.** The score is a knowledge-base overlap measure, not a calibrated
  probability.
- **No clinical validation.** The system has not been reviewed by clinicians or tested against
  patient outcomes.
- **Source mapping is manual.** Facts were mapped by students from public pages; a clinical
  reviewer should verify them before any real-world use.
- **English only.**
- **Not for emergencies.** The safety messages are general and cannot triage a real emergency.

---

## 20. Future Improvements

- Expand to a larger, expert-reviewed ontology (for example SNOMED CT or ICD-11 mappings).
- Add richer OWL semantics and an RDF reasoner for inferred class relationships.
- Move from a local Turtle file to a triple store such as GraphDB, Fuseki or Neo4j (with RDF
  support) for larger datasets.
- Add temporal reasoning (symptom duration and onset).
- Add severity, age-band and duration inputs with clinically reviewed rules.
- Add probabilistic or Bayesian ranking only after proper calibration and validation.
- Add multilingual UI and localisation of medical content.
- Add clinician review workflow and a contribution process for new facts.
- Add exportable explanation reports (PDF) for teaching.
- Add end-to-end browser tests and accessibility audits to CI.

Any future probabilistic component would need clinical validation and must remain clearly
separated from the educational knowledge graph.

---

## 21. Troubleshooting

| Problem | Solution |
|---|---|
| "Cannot reach the backend" | Start `uvicorn backend.main:app --reload` in `medical-kg-assistant/` |
| "Knowledge base unavailable" | Run `python scripts/build_kg.py`, then restart the server |
| Graph area is empty | Check `frontend/vendor/cytoscape.min.js` exists; reload the page |
| `ModuleNotFoundError` | Activate the virtual environment and run `pip install -r requirements.txt` |
| Port 8000 already in use | `uvicorn backend.main:app --reload --port 8001` |
| PowerShell will not activate venv | Use `cmd` with `venv\Scripts\activate.bat`, or the process-scoped execution policy command above |
| Validator warns about a blocked URL | Some publishers reject automated requests; open the link manually to confirm it exists |

---

## 22. Group Contributions

| Member | Contribution |
|---|---|
| Awais Khan | Knowledge-base research and data authoring, RDF modelling, reasoning rules, validation, documentation |
| M Hassaan Adil | Backend API and services, frontend interface and graph visualisation, testing, demonstration preparation |

Both members reviewed the medical mappings, safety language and final demonstration flow.

---

## 23. Academic Integrity and Disclaimer

This project was created for a university course to demonstrate knowledge representation,
graph-based querying, rule-based reasoning, explainability and responsible use of medical
information. It is not a medical product, has not been clinically validated, and must not be
used to make health decisions.

If you are concerned about your health, consult a qualified healthcare professional. In an
emergency, contact your local emergency service immediately.
