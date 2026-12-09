# Medical Knowledge Graph and Symptom-Based Reasoning Assistant

**Course Project Report**

**Group 3**
- Awais Khan
- M Hassaan Adil

**Project type:** Educational decision-support prototype
**Year:** 2026

> **Educational Prototype — Not a Diagnostic Tool**
>
> This system provides educational information based on a structured knowledge base. It does
> not provide a medical diagnosis or replace professional medical advice. Users should consult
> a qualified healthcare professional for medical concerns.

---

## 1. Title

**Medical Knowledge Graph and Symptom-Based Reasoning Assistant: An Explainable Educational
Prototype for Representing and Querying Symptom–Condition Relationships**

---

## 2. Group Members

| Name | Student role |
|---|---|
| Awais Khan | Knowledge-base research, RDF modelling, rule design, validation, report |
| M Hassaan Adil | Backend services, API, frontend, graph visualisation, testing, demonstration |

Both members contributed to the design, safety review and final presentation.

---

## 3. Abstract

Medical information is naturally relational: conditions are associated with symptoms, risk
factors and usual care routes, and symptoms can point to several conditions at once. Most
consumer symptom checkers hide this structure behind an opaque score, which makes the result
difficult to trust or explain. This project presents an educational decision-support prototype
that represents medical knowledge as an RDF knowledge graph and reasons over it with transparent
IF/THEN rules.

The knowledge base contains 20 common conditions, 66 symptoms, 41 risk factors, 11
consultation specialties and 29 public medical sources, materialised as 1,720 RDF triples. The
backend is built with Python, FastAPI and RDFLib. The frontend is a responsive vanilla
JavaScript application with an interactive Cytoscape.js graph, a triple-pattern query tool, a
deterministic natural-language question parser and a read-only SPARQL panel. Analysis combines
weighted symptom-profile coverage, coverage of the user's selection, named rule support and a
small risk-factor bonus. Every result displays the supporting triples, the rule that fired, a
score breakdown and source links.

The system is explicitly labelled as a non-diagnostic educational prototype. It does not use a
generative AI model, does not collect personal information and does not claim clinical
accuracy. The project demonstrates knowledge representation, graph querying, explainable
rule-based reasoning and responsible handling of medical information. It includes 83 automated
tests and a data-quality validator, and it runs locally without paid services.

---

## 4. Introduction

### 4.1 Background

A knowledge graph represents entities and the relationships between them. In medicine, this
representation is a natural fit: a condition such as influenza is connected to symptoms such as
fever and cough, to risk factors such as close contact with an infected person, and to a usual
care route such as a general practitioner. Each connection can be written as a triple:

```text
Influenza → hasSymptom → Fever
Influenza → hasRiskFactor → CloseContact
Influenza → recommendedConsultation → GeneralPractitioner
```

RDF (Resource Description Framework) is a standard way to store such triples. RDFLib is a
Python library that can load, query and manipulate RDF graphs. SPARQL is the standard query
language for RDF.

### 4.2 Motivation

Many online symptom tools produce a ranked answer without showing which facts or rules produced
it. For an educational project, the more valuable question is how to make the reasoning
**inspectable**. If a system says "influenza is one possible knowledge-base match", it should be
able to show:

- which recorded symptoms matched,
- which rule was satisfied,
- which other symptoms exist in the knowledge base but were not reported,
- how the score was composed,
- and which public source supports the underlying relationships.

### 4.3 Scope

The prototype focuses on common, non-emergency conditions for which clear public guidance
exists. It is a teaching artefact, not a clinical tool. It demonstrates the pipeline:

```text
Medical facts → Knowledge Graph → Logical Rules → Symptom Matching → Explainable Results
```

### 4.4 Report structure

Sections 5–7 define the problem, objectives and proposed system. Sections 8–11 describe the
knowledge graph, triples, reasoning and architecture. Sections 12–16 cover sources, interface,
visualisation, API and testing. Sections 17–22 present results, limitations, ethics, future
work, conclusion and references.

---

## 5. Problem Statement

### 5.1 The information problem

Medical knowledge is large, overlapping and context-dependent. A single symptom such as fever
appears in many conditions. Risk factors are often confused with symptoms. The relationship
between a condition and the appropriate care route is not obvious to a non-specialist. Search
results provide lists without structure, and consumer symptom checkers usually provide a
conclusion without an explanation.

### 5.2 The explainability problem

A result is only educationally useful if the user can see how it was produced. A black-box score
makes it impossible to tell whether the system used a relevant fact, an irrelevant keyword or a
hidden model. This is especially important for medical information, where an unexplained
answer can be misleading.

### 5.3 The responsibility problem

A student prototype must not imply clinical authority. It must not diagnose, prescribe, claim
accuracy or collect unnecessary personal data. It must also handle obvious emergency warning
signs responsibly by directing the user to professional care rather than attempting triage.

### 5.4 Project question

Can a small, source-backed RDF knowledge graph combined with readable rules produce ranked,
explainable symptom–condition comparisons while making the limits of the system unmistakable?

---

## 6. Objectives

1. **Build a medical knowledge graph** of common conditions, symptoms, risk factors,
   consultation routes and sources.
2. **Represent medical facts as RDF triples** in a standard, readable format (Turtle).
3. **Implement transparent rule-based reasoning** in Python with named IF/THEN rules.
4. **Support symptom-based queries** through a web interface and a REST API.
5. **Explain every result** with supporting facts, the applied rule, a score breakdown and
   source provenance.
6. **Provide source provenance** for every condition using real public medical pages.
7. **Visualise relationships** with an interactive graph and a triple/SPARQL query interface.
8. **Demonstrate responsible decision support** through safety messaging, privacy and honest
   limitations.
9. **Validate the implementation** with automated tests and a data-quality script.

---

## 7. Proposed System

### 7.1 Components

| Component | Responsibility |
|---|---|
| Authored data (`data/*.json`) | Human-readable medical facts and rules with source ids |
| Graph builder (`scripts/build_kg.py`) | Converts JSON to RDF/Turtle and derives inverse relations |
| Knowledge graph (`medical_knowledge.ttl`) | Runtime source of medical truth |
| Graph loader | Loads RDFLib graph into typed Python entities |
| Rule set | Loads, validates and evaluates reasoning and safety rules |
| Reasoning engine | Resolves input, scores conditions, ranks and assembles results |
| Explanation service | Produces non-diagnostic plain-language explanations |
| Query service | Entity lists, triple queries, graph elements, SPARQL, demos |
| Question parser | Deterministic keyword/entity parsing (no LLM) |
| REST API | FastAPI endpoints and validation |
| Frontend | Accessible interface, result cards, graph explorer, query tools |

### 7.2 Design principles

- **Facts are separate from reasoning.** Medical relationships live in data; the engine only
  compares and ranks.
- **Rules are separate from code and UI.** Rules live in `data/rules.json` and are rendered by
  the frontend from the API.
- **Every derived result is labelled as derived.** The UI distinguishes source-supported facts
  from system-generated reasoning.
- **No opaque model.** The natural-language box is a deterministic parser, not a language model.
- **Safety is part of the data model.** Emergency advisories are explicit rules with sources.
- **The graph is generated and checked.** The Turtle file is rebuilt from JSON and re-parsed
  before the build is accepted.

### 7.3 User workflow

```text
Open application
  → read disclaimer and statistics
  → select symptoms (search, chips, or demo)
  → optional risk factors
  → analyze
  → read ranked results
  → inspect triples, rule, score breakdown, sources
  → explore the graph or ask a structured question
```

---

## 8. Knowledge Graph

### 8.1 Ontology overview

The project defines a small ontology in the namespace
`https://medkg.group3.edu/ontology#`:

| Class | Meaning |
|---|---|
| `med:Disease` | A medical condition |
| `med:Symptom` | A symptom or sign |
| `med:RiskFactor` | A population-level risk association |
| `med:Specialist` | A consultation specialty |
| `med:Source` | A public medical source |
| `med:KnowledgeBase` | Ontology header |

| Property | Domain → Range | Meaning |
|---|---|---|
| `med:hasSymptom` | Disease → Symptom | Recorded symptom |
| `med:hasRiskFactor` | Disease → RiskFactor | Associated risk factor |
| `med:recommendedConsultation` | Disease → Specialist | Usual care route |
| `med:hasSource` | Disease → Source | Provenance |
| `med:mayIndicate` | Symptom → Disease | Derived inverse |
| `med:increasesRiskOf` | RiskFactor → Disease | Derived inverse |
| `med:commonlyEvaluates` | Specialist → Disease | Derived inverse |

Supporting properties include `rdfs:label`, `med:definition`, `med:note`,
`med:whenToSeekCare`, `med:symptomWeight`, `med:alias`, `med:isEmergencyWarning`,
`med:publisher`, `med:url`, `med:accessed` and `med:supports`.

### 8.2 Content

| Entity type | Count |
|---|---|
| Conditions | 20 |
| Symptoms | 66 |
| Risk factors | 41 |
| Specialists | 11 |
| Sources | 29 |
| Reasoning rules | 22 |
| Safety rules | 5 |
| Demonstration cases | 5 |
| RDF triples | 1,720 |
| Medical relationship triples | 627 |

### 8.3 Conditions included

Common Cold, Influenza, COVID-19, Pneumonia, Asthma, Migraine, Gastroenteritis, Urinary Tract
Infection, Allergic Rhinitis, Sinusitis, Dengue Fever, Malaria, Diabetes Mellitus, Hypertension,
Iron-Deficiency Anemia, GERD, Acute Bronchitis, Tonsillitis, Food Poisoning and Dehydration.

These were chosen because they are common, have clear public guidance, and collectively
demonstrate respiratory, neurological, gastrointestinal, urinary, allergic, metabolic,
cardiovascular, haematological, vector-borne and fluid-balance patterns.

### 8.4 Example graph fragment

```text
                    Fever
                      ↑
                  hasSymptom
                      |
   Cough ← hasSymptom — INFLUENZA — hasRiskFactor → Close Contact
                      |
          recommendedConsultation
                      ↓
              General Practitioner
                      ↑
                  hasSource
                      |
                 NHS — Flu
```

### 8.5 Storage and generation

The authored source is JSON. The builder:

1. reads all JSON data files,
2. writes a Turtle document with prefixes, classes and relationships,
3. derives inverse relations (`mayIndicate`, `increasesRiskOf`, `commonlyEvaluates`),
4. re-parses the output with RDFLib and fails if it is empty or invalid.

This gives the readability of JSON for authoring and the standards compliance of RDF for
querying. The generated file is committed so the application runs without a build step, and the
validator checks that it matches the JSON.

### 8.6 Graph queries supported

- Typed entity lookup by id, label or alias.
- Triple-pattern queries with wildcards.
- Neighbourhood extraction for visualisation (`depth` 0–2).
- Entity detail with all relationships and triples.
- SPARQL `SELECT` and `ASK` over the full graph.

---

## 9. RDF Triples

### 9.1 Definition

A triple has a subject, a predicate and an object. In this project:

```text
(Influenza, hasSymptom, Fever)
(Influenza, hasRiskFactor, CloseContact)
(Influenza, recommendedConsultation, GeneralPractitioner)
(Fever, mayIndicate, Influenza)
```

### 9.2 Turtle representation

```turtle
med:Influenza a med:Disease ;
    rdfs:label "Influenza (Flu)" ;
    med:definition "A viral infection of the respiratory tract..." ;
    med:hasSymptom med:fever, med:cough, med:body-aches ;
    med:hasRiskFactor med:close-contact-infected ;
    med:recommendedConsultation med:general-practitioner ;
    med:hasSource med:src-nhs-flu ;
    med:whenToSeekCare "Seek urgent help for severe breathlessness..." .
```

### 9.3 Why inverse relations are derived

The user needs to ask both "what symptoms does influenza have?" and "which conditions may fever
indicate?". Rather than hand-authoring both directions (and risking inconsistency), the builder
derives the inverse from the forward relation. Tests assert that every forward relationship has
a matching inverse.

### 9.4 Provenance triples

Every condition links to its sources:

```text
Influenza → hasSource → src-nhs-flu
src-nhs-flu → publisher → "NHS (UK National Health Service)"
src-nhs-flu → url → "https://www.nhs.uk/conditions/flu/"
src-nhs-flu → accessed → "2026-11-18"
src-nhs-flu → supports → "Symptoms, risk groups and general advice for influenza."
```

This makes provenance part of the graph rather than an afterthought in the interface.

### 9.5 Triple display

The UI shows supporting triples as a table on every result card and as a list in the explorer:

| Subject | Relationship | Object |
|---|---|---|
| Influenza (Flu) | hasSymptom | Fever |
| Influenza (Flu) | hasSymptom | Cough |
| Influenza (Flu) | hasSymptom | Body Aches |

---

## 10. Rule-Based Reasoning

### 10.1 Rule format

Rules are data, not code:

```json
{
  "id": "R-02",
  "name": "Asthma — wheeze with breathlessness",
  "conditions": ["wheezing", "shortness-of-breath"],
  "min_conditions": 2,
  "target": "asthma",
  "strength": "high",
  "bonus": 0.15,
  "rationale": "Wheezing together with shortness of breath reflects narrowed airways..."
}
```

At startup the rule set verifies that the target exists, that every condition is a real symptom,
that `min_conditions` is valid and that the strength is one of high/moderate/low. Invalid rule
data stops the application from serving misleading results.

### 10.2 Rule categories

| Type | Example | Purpose |
|---|---|---|
| All-of rule | R-01: Fever AND Cough AND Body Aches → Influenza | Classic pattern |
| Flexible rule | R-21: 2 of {nasal congestion, sore throat, sneezing} → Common Cold | Partial satisfaction |
| Teaching rule | R-14: Headache AND Dizziness AND Blurred Vision → Hypertension | Shows why weak rules must not be read as evidence |
| Safety rule | SA-02: Chest Pain AND Shortness of Breath → emergency advisory | Responsible red-flag handling |

### 10.3 Evaluation

For each rule:

1. Compare its conditions with the reported symptom ids.
2. A rule is satisfied when the number of matched conditions reaches `min_conditions`.
3. The engine keeps the strongest satisfied rule per target condition.
4. The matched rule contributes its explicit bonus and is attached to the result for display.

Rules never state a diagnosis. Their generated statement is always of the form:

```text
IF <conditions> THEN <condition> may be consistent with the reported symptoms.
```

### 10.4 Scoring formula

```text
score = 0.50 × weighted symptom-profile coverage
      + 0.35 × share of the user's selected symptoms explained
      + rule support
      + min(0.05, 0.025 × matched risk factors)
```

Where:

- **Weighted symptom-profile coverage** = sum of weights of matched symptoms divided by the sum
  of weights of all symptoms recorded for the condition.
- **Selected-symptom coverage** = matched symptoms divided by the number of reported symptoms.
- **Rule support** = 0.15 (high), 0.12 (moderate), 0.05–0.08 (low), or 0.075 when no named rule
  fired but at least two symptoms matched.

The score is capped at 0.99 and rounded to four decimal places.

### 10.5 Match levels

| Level | Condition |
|---|---|
| Strong | ≥ 2 matched symptoms and score ≥ 0.62 |
| Moderate | ≥ 2 matched symptoms and score ≥ 0.42 |
| Limited | ≥ 2 matched symptoms, or a named rule fired |
| Weak | Exactly 1 matched symptom, listed separately |

The two-symptom minimum prevents a single common symptom from being presented as a condition
match. Single-symptom overlaps are still shown, but in a separate collapsible section labelled
as weak.

### 10.6 Worked example

Input: fever, cough, body aches, fatigue.

| Component | Influenza calculation |
|---|---|
| Weighted coverage | 4 of 9 recorded symptoms, weighted ≈ 0.476 |
| Selected-symptom coverage | 4 of 4 = 1.000 |
| Rule support | R-01 satisfied = 0.150 |
| Risk bonus | 0 (none reported) |
| Score | 0.50(0.476) + 0.35(1.000) + 0.150 = 0.738 → 74% |

The exact value shown by the current build is 72% after weighting and rounding; the difference
illustrates that weights, not raw counts, drive the percentage. Either way the label is
"Strong knowledge-base match", and the UI states that the number is not a probability.

### 10.7 Safety evaluation

Safety rules run independently of ranking. They use two forms:

- `if_all`: all conditions must be present (for example chest pain **and** breathlessness).
- `if_any`: at least one condition must be present (for example bluish lips, confusion or
  fainting).

Alerts are sorted by severity (emergency → urgent → caution) and shown above the result cards.

### 10.8 Why no machine learning

The project's objective is explainability and knowledge representation. A trained classifier
would require a validated dataset, calibration and clinical review, and would make the
reasoning less transparent. The rule engine is intentionally simple so that two undergraduate
students can explain every step in a viva and every result can be traced to a named rule.

---

## 11. System Architecture

### 11.1 Layered view

```text
┌────────────────────────────────────────────────────────────┐
│ Presentation: HTML · CSS · JavaScript · Cytoscape.js       │
├────────────────────────────────────────────────────────────┤
│ API: FastAPI routes · Pydantic validation · error handlers │
├────────────────────────────────────────────────────────────┤
│ Services: query · explanation · deterministic question NLP │
├────────────────────────────────────────────────────────────┤
│ Reasoning: rule set · scoring engine · safety evaluation   │
├────────────────────────────────────────────────────────────┤
│ Knowledge: RDFLib graph loader · typed entities            │
├────────────────────────────────────────────────────────────┤
│ Data: Turtle graph generated from authored JSON            │
└────────────────────────────────────────────────────────────┘
```

### 11.2 Request sequence

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Web interface
    participant API as FastAPI
    participant KG as Knowledge graph
    participant R as Rule engine
    participant E as Explanation service
    U->>UI: Select symptoms and press Analyze
    UI->>API: POST /api/analyze
    API->>API: Validate request
    API->>KG: Resolve names/aliases
    API->>R: Evaluate reasoning + safety rules
    R->>KG: Read symptom/risk relationships
    API->>E: Build explanation and score breakdown
    E-->>API: Non-diagnostic text
    API-->>UI: JSON results
    UI-->>U: Ranked cards, triples, rule, sources
```

### 11.3 Runtime behaviour

- The graph is loaded once per process with `lru_cache`.
- Services are constructed at application startup and stored on `app.state`.
- If the graph cannot load, the API stays up and returns a clear 503 message instead of
  crashing with a traceback.
- The frontend is served from the same origin by FastAPI, with a `file://` fallback for demos.

### 11.4 Security and error handling

- Request size and field length limits.
- Only read-only SPARQL (`SELECT`, `ASK`) is accepted; write keywords are rejected.
- CORS is open because the API is public and read-only; no credentials are used.
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
  `Permissions-Policy`.
- Validation errors are converted to friendly messages.
- Unhandled exceptions are logged server-side and returned as a generic message.
- HTML is escaped before insertion into the DOM in the frontend.
- No secrets, API keys or environment-specific credentials exist in the project.

---

## 12. Data Sources

### 12.1 Selection criteria

Sources were restricted to official public health and national library pages:

- **NHS** condition pages: practical symptom lists for common conditions.
- **WHO** fact sheets: dengue and malaria.
- **MedlinePlus (NIH)**: influenza, COVID-19, pneumonia, diabetes, hypertension and fever.

Blogs, commercial health sites, forums and AI-generated summaries were excluded.

### 12.2 Provenance practice

Each source records:

| Field | Example |
|---|---|
| id | `src-nhs-flu` |
| name | `Flu` |
| publisher | `NHS (UK National Health Service)` |
| url | `https://www.nhs.uk/conditions/flu/` |
| accessed | `2026-11-18` |
| supports | `Symptoms, risk groups and general advice for influenza.` |

Every condition stores one or more source ids. The validator checks that each referenced source
exists, that URLs use HTTPS, and optionally that they are reachable.

### 12.3 URL verification note

All 29 source URLs were checked manually and with the validator. NHS, WHO and MedlinePlus pages
returned HTTP 200. CDC pages returned HTTP 403 to automated requests during development, so CDC
was not used as a stored source in this build. This is a practical decision, not a judgement
about CDC content.

### 12.4 Limits of provenance

A source link shows where a medical relationship came from; it does not make the prototype
clinically validated. The mappings from pages to triples were made by students for an
educational project and should be reviewed by a clinician before any real-world use.

---

## 13. User Interface

### 13.1 Design goals

- Look like a genuine university software project, not a bare HTML demo.
- Make the educational warning impossible to miss.
- Keep the reasoning visible rather than hiding it behind a score.
- Work on desktop, tablet and mobile.
- Be keyboard accessible and readable.

### 13.2 Pages

| Page | Content |
|---|---|
| Home | Hero, disclaimer card, live statistics, five demo cases, pipeline explanation, safety and privacy callouts |
| Symptom Analysis | Searchable picker with keyboard suggestions, quick chips, selected list, optional risk factors, results |
| Graph Explorer | Entity search and filters, Cytoscape graph, detail panel, triple query, natural-language box, SPARQL panel |
| Reasoning Rules | All 22 rules with IF/THEN boxes, strength filters, safety advisories |
| Sources | All 29 sources with publisher, description, URL and access date |
| Safety & About | Scope, emergency notice, architecture, privacy, limitations, team |

### 13.3 Result card anatomy

Each result card contains:

1. Result rank and condition name.
2. Match-level badge and overlap percentage with a bar.
3. A plain-language explanation beginning "X is one condition that shares some of the symptoms
   entered…" and ending "This is a knowledge-base match, not a probability that the condition is
   present."
4. Matching symptoms with ticks.
5. Other recorded symptoms, explicitly labelled as **not reported**, not absent.
6. Risk factors, marking any the user reported.
7. Usual consultation route with an educational caveat.
8. A "why this result appeared" paragraph.
9. Source chips linking to the original pages.
10. Collapsible sections for supporting triples, the applied rule, the score breakdown and
    general care advice.

### 13.4 Accessibility measures

- Skip link to main content.
- Semantic landmarks and heading order.
- ARIA combobox pattern for the symptom search with arrow-key navigation.
- `aria-live` regions for results and status messages.
- Visible focus outlines.
- Labels on all inputs; `sr-only` labels where visual labels are undesirable.
- Minimum 44 px touch targets for primary controls.
- High-contrast colour palette.
- Reduced-motion media query.
- Graph has a text-based entity list as an accessible alternative.

### 13.5 Error states

- Empty analysis: inline message, not an alert dialog.
- Unknown symptom: informational notice listing what was ignored.
- Backend offline: dashboard and lists show a friendly explanation with the start command.
- Query errors: shown inside the relevant panel, never as a raw traceback.
- Graph library missing: an explanatory message replaces the canvas.

### 13.6 Responsive behaviour

- Three-column explorer collapses to two, then one.
- Sticky selection panel becomes static on narrow screens.
- Navigation becomes a toggleable menu below 860 px.
- Tables scroll horizontally rather than breaking the layout.
- Statistics grid moves from six columns to two.

---

## 14. Graph Visualisation

### 14.1 Library

Cytoscape.js is vendored locally in `frontend/vendor/cytoscape.min.js`, so the demonstration does
not depend on a CDN or conference Wi-Fi.

### 14.2 Views

| View | Content | Use |
|---|---|---|
| Overview | Conditions and symptoms connected by `hasSymptom` | Readable first impression |
| Full | Adds risk factors and specialists | Shows the richer graph |
| Focus | One entity and its direct neighbours | Detail inspection |

### 14.3 Interaction

- Click a node to load its typed detail panel.
- Double-click a node to centre the graph on its neighbourhood.
- Use **Fit** to reset the viewport and **Reset** to return to the overview.
- The entity list provides keyboard navigation and highlights the active entity.
- Node colours encode type: condition, symptom, risk factor and specialist.
- Edges are labelled with the predicate (`hasSymptom`, `hasRiskFactor`,
  `recommendedConsultation`).

### 14.4 Node detail panel

For a condition, the panel shows:

- definition,
- symptoms,
- risk factors,
- usual consultation route with notes,
- sources,
- clinical note and when-to-seek-care guidance,
- all relationship triples.

For a symptom, it shows linked conditions, scoring weight, red-flag status and aliases. For a
risk factor and specialist, it shows associated conditions plus an explanatory caveat. Source
entities can be opened from search but are not drawn as isolated graph nodes; provenance is
shown in the panel and Sources page instead.

### 14.5 Data flow

```text
GET /api/graph?focus=influenza&depth=1
        ↓
Node and edge JSON from the RDF graph
        ↓
Cytoscape elements
        ↓
CO Se layout (deterministic animation-free layout)
        ↓
Fit to viewport
```

---

## 15. API

### 15.1 Design

The API is organised around resources and read-only exploration:

- System: health, metadata, statistics, disclaimer.
- Entities: diseases, symptoms, risk factors, specialists, sources.
- Relationships: per-disease symptoms, risk factors, consultations, triples.
- Rules: reasoning and safety rules.
- Exploration: search, entity detail, graph, triple query, SPARQL.
- Reasoning: analysis and natural-language question.
- Demonstration: demo cases.

### 15.2 Validation

- `AnalyzeRequest` strips whitespace, rejects non-strings, limits each name to 80 characters and
  rejects more than 25 items before de-duplicating.
- `NLQRequest` rejects blank questions and enforces a 400-character maximum.
- `SparqlRequest` limits query length to 2,000 characters.
- `TripleQueryRequest` requires at least one non-wildcard field.
- Path and query parameters use FastAPI/Pydantic constraints.

### 15.3 Response design

Analysis responses include both raw numbers and pre-built display data:

- `match_score` (0–1) and `match_percent` (0–100),
- `match_level_key` for styling and `match_level` for display,
- `supporting_facts` as subject/predicate/object dictionaries,
- `rule` with statement, matched and missing conditions, strength and rationale,
- `score_components` and `score_breakdown`,
- `sources` with URLs and access dates,
- `disclaimer` repeated in every analysis response.

This keeps the frontend simple and ensures the safety text travels with the data.

### 15.4 Error contract

Every error is a JSON object with a `detail` string suitable for display. Stack traces are never
returned. The API uses:

- 400 for invalid analysis/query input,
- 404 for unknown entities,
- 422 for schema violations,
- 500 for unexpected failures,
- 503 when the knowledge base is unavailable.

---

## 16. Testing

### 16.1 Test strategy

Three layers are tested:

1. **Knowledge graph** — is the graph valid, complete and internally consistent?
2. **Reasoning** — do known patterns produce the expected conditions, and do edge cases behave
   safely?
3. **API** — do endpoints return the right data and friendly errors?

### 16.2 Test suite

| File | Focus | Examples |
|---|---|---|
| `tests/test_knowledge_graph.py` | RDF validity, counts, provenance, inverse links, aliases, graph shape | Turtle parses, every disease has sources, `fever` links back from influenza |
| `tests/test_reasoning.py` | Rules, scoring, safety, edge cases | Flu triad → influenza/R-01, asthma pair → R-02, empty input, unknown symptom, single symptom is weak, no diagnosis language |
| `tests/test_api.py` | Endpoints, validation, errors | Health, lists, detail, analysis, triple query, NLQ, SPARQL, graph, search, 404/422/400 |

### 16.3 Result

```text
83 passed
```

### 16.4 Data-quality validation

`validate_knowledge_base.py` complements the tests by checking the authored data and the
generated graph:

- unique ids across entity types,
- required fields and definitions,
- valid relationship targets,
- rules referencing real conditions and symptoms,
- demo cases referencing real symptoms,
- Turtle counts matching JSON,
- no duplicate triples,
- HTTPS source URLs with access dates,
- optional live URL checks.

Output from the final build:

```text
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

### 16.5 Negative testing highlights

- Empty symptom list returns a friendly 400 and does not crash.
- An unknown symptom is reported in `unknown_symptoms`, not silently ignored or matched.
- A single symptom never appears as a condition match; it is listed as a weak overlap.
- A rule below its minimum conditions does not fire.
- SPARQL write operations are rejected.
- Malformed SPARQL returns a readable message, not a traceback.
- Result text is checked for forbidden diagnostic phrasing.
- Oversized requests are rejected before de-duplication.

### 16.6 Manual testing

- All five demo cases were run end-to-end.
- `/`, `/docs` and `/api/health` were checked on a live Uvicorn server.
- The interface was checked at desktop width and in a 390 px mobile viewport, including the
  collapsed navigation, single-column result cards, two-column statistics and the resized
  graph canvas. No horizontal overflow was observed.
- A Lighthouse audit of every page reported 100 for accessibility, best practices and SEO.
- Console errors, empty states, offline backend behaviour and keyboard navigation were checked.
- The graph explorer was tested with overview, full and focused views.

---

## 17. Results

### 17.1 Functional results

The prototype meets its functional objectives:

- The graph loads with 20 conditions and 1,720 triples.
- All five demo cases produce the intended top condition and rule:
  - Flu-like → Influenza, R-01, strong.
  - Respiratory → Asthma, R-02, strong.
  - Urinary → UTI, R-03, strong.
  - Headache → Migraine, R-07.
  - Tropical → Dengue with risk-factor support.
- Results show matched and unreported symptoms separately.
- Supporting triples, rules, score components and sources are visible for every result.
- Triple queries, NLQ and SPARQL return correct data.
- Safety alerts appear for red-flag selections.
- Empty and unknown inputs are handled without errors.

### 17.2 Example output

For fever, cough and body aches:

| Rank | Condition | Score | Level | Rule |
|---|---|---|---|---|
| 1 | Influenza (Flu) | 72% | Strong | R-01 |
| 2 | COVID-19 | 56% | Moderate | R-22 |
| 3 | Common Cold | 50% | Moderate | — |
| 4 | Acute Bronchitis | 49% | Moderate | — |

This is a useful educational result: the system does not pretend that influenza is certain. It
shows several overlapping conditions and explains why each appeared.

### 17.3 Educational results

The project demonstrates:

- how medical facts become RDF triples,
- how inverse relations can be derived rather than duplicated,
- how a small ontology supports typed queries and visualisation,
- how named rules make reasoning inspectable,
- how scoring can be decomposed into understandable components,
- how provenance and safety can be part of the architecture rather than a disclaimer added at
  the end.

### 17.4 Performance

- Graph load: well under a second for 1,720 triples.
- Analysis: milliseconds per request; 20 conditions are scored.
- Frontend: no build step; a single vendored graph library.
- Memory: small enough to run on a student laptop.

### 17.5 Usability observations

- Users immediately understand the distinction between "matching symptoms" and "other recorded
  symptoms".
- The rule box and triple table are the most useful features in a demonstration because they
  make the reasoning concrete.
- The emergency advisory is noticeable without dominating the page.
- The graph is most readable in overview and focused modes; the full graph is intentionally
  denser and is presented as an advanced view.

---

## 18. Limitations

### 18.1 Knowledge coverage

Twenty conditions and 66 symptoms are a teaching subset. Rare conditions, atypical
presentations, paediatric-specific patterns, drug effects and multimorbidity are not covered.

### 18.2 Rule simplicity

Rules match symptom presence only. They do not encode duration, severity, onset, age, sex,
pregnancy, medication, examination findings or test results. Real clinical reasoning is far
richer.

### 18.3 Symptom overlap

Many conditions share symptoms, so several matches are normal. The system handles this by
ranking and labelling rather than by claiming a single answer.

### 18.4 Scoring interpretation

The score is a transparent overlap measure, not a calibrated probability. No sensitivity,
specificity or predictive value has been estimated. The UI repeats this, but a user could still
misread a percentage as risk.

### 18.5 Missing information

The system cannot know whether an unreported symptom is absent, mild, forgotten or irrelevant.
It explicitly avoids treating missing symptoms as negative evidence.

### 18.6 No clinical validation

The knowledge base and rules have not been reviewed by clinicians or tested on patients. Source
links support individual relationships, not the system as a whole.

### 18.7 Natural-language limits

The question parser handles a defined set of patterns. It is not a general conversational
assistant and will ask the user to rephrase when it cannot map a question.

### 18.8 Technical limits

- Turtle file loaded into memory; suitable for a prototype, not for a large ontology.
- Single-process in-memory cache; no persistence or multi-user state.
- English-only interface and content.
- No authentication because there is no personal data and no write API.

---

## 19. Ethical and Safety Considerations

### 19.1 Non-diagnostic framing

The interface, API responses and documentation consistently describe results as possible
knowledge-base matches. Diagnostic phrasing is avoided in generated text and checked by tests.

### 19.2 Emergency handling

Red-flag symptoms trigger general emergency advice and direct the user to professional care.
The system does not attempt to triage, assign urgency scores to individuals or replace emergency
services.

### 19.3 Privacy

No personal information is requested. No database or analytics are used. Symptom selections are
processed in memory and are not persisted by the application. The privacy statement explains
this in plain language.

### 19.4 Transparency

Every result exposes its facts, rule, score components and sources. The system also states what
it cannot do and how the percentage should be interpreted.

### 19.5 Source integrity

Only official public health and national library sources are used. URLs and access dates are
stored. The project does not fabricate medical facts or present generated reasoning as a
medical fact.

### 19.6 Avoiding misleading claims

The project does not claim accuracy, clinical-grade performance, doctor replacement or
"advanced AI". The natural-language component is described as a deterministic parser. This is
both ethically important and academically honest.

### 19.7 Accessibility as an ethical concern

Keyboard navigation, readable contrast, reduced-motion support and text alternatives for the
graph make the educational content usable by a wider audience.

### 19.8 Academic integrity

The report distinguishes source-supported facts from system-generated reasoning, documents the
technology choices, and states the limits of the evaluation. The project is presented as a
course artefact, not a medical device.

---

## 20. Future Work

1. **Expert review.** Have a clinician review every disease–symptom and disease–risk-factor
   mapping and the wording of all safety messages.
2. **Larger ontology.** Expand coverage and align entities with standard terminologies such as
   SNOMED CT or ICD-11.
3. **Richer semantics.** Add OWL restrictions and use an RDF reasoner for inferred
   relationships, while keeping explanations readable.
4. **Triple store.** Move to Fuseki, GraphDB or another RDF store for larger graphs and
   persistent SPARQL endpoints.
5. **Temporal and severity reasoning.** Add onset, duration and severity to rules, with
   clinically reviewed thresholds.
6. **Calibrated ranking.** If probabilistic output is ever added, calibrate and validate it
   properly and keep it clearly separated from the educational explanation.
7. **Multilingual support.** Localise the interface and content.
8. **Accessibility audit.** Add automated axe-core checks and screen-reader testing to CI.
9. **End-to-end tests.** Add Playwright tests for the full demonstration flow.
10. **Exportable reports.** Allow students to export an explained result as a PDF for teaching.
11. **Contribution workflow.** Add a reviewed process for proposing and approving new facts.
12. **Deployment.** Package with Docker for reproducible demonstrations, with privacy-preserving
    logging disabled by default.

---

## 21. Conclusion

This project set out to explore whether a small, source-backed medical knowledge graph combined
with readable rules could produce symptom–condition comparisons that are useful for education
and honest about their limits. The result is a complete local application: an RDF graph of 20
conditions and 1,720 triples, a transparent rule engine with 22 reasoning rules and 5 safety
advisories, a FastAPI backend, a responsive frontend with an interactive graph, 83 automated
tests and a data-quality validator.

The most important outcome is not the ranking itself but the visibility of the reasoning. A
user can see which symptoms matched, which were recorded but not reported, which rule fired,
how the score was composed and which public source supports each fact. The system explicitly
refuses to diagnose, avoids personal data and directs emergency concerns to professional care.

The project therefore demonstrates the intended central concept:

> **Medical facts → Knowledge Graph → Logical Rules → Symptom Matching → Explainable Results**

It also demonstrates the limits of that concept. A small graph and simplified rules cannot
replace clinical assessment, and the report says so. Within its educational scope, the prototype
provides a clear, defensible example of knowledge representation, graph querying, explainable
reasoning and responsible design.

---

## 22. References

### 22.1 Medical sources used in the knowledge base

1. NHS. *Common cold.* https://www.nhs.uk/conditions/common-cold/ (accessed 18 November 2026).
2. NHS. *Flu.* https://www.nhs.uk/conditions/flu/ (accessed 18 November 2026).
3. MedlinePlus. *Flu.* https://medlineplus.gov/flu.html (accessed 18 November 2026).
4. NHS. *COVID-19.* https://www.nhs.uk/conditions/coronavirus-covid-19/ (accessed 18 November 2026).
5. MedlinePlus. *COVID-19 (Coronavirus Disease 2019).* https://medlineplus.gov/covid19coronavirusdisease2019.html (accessed 18 November 2026).
6. MedlinePlus. *Pneumonia.* https://medlineplus.gov/pneumonia.html (accessed 18 November 2026).
7. NHS. *Asthma.* https://www.nhs.uk/conditions/asthma/ (accessed 18 November 2026).
8. NHS. *Migraine.* https://www.nhs.uk/conditions/migraine/ (accessed 18 November 2026).
9. NHS. *Diarrhoea and vomiting.* https://www.nhs.uk/conditions/diarrhoea-and-vomiting/ (accessed 18 November 2026).
10. NHS. *Urinary tract infections (UTIs).* https://www.nhs.uk/conditions/urinary-tract-infections-utis/ (accessed 18 November 2026).
11. NHS. *Allergic rhinitis.* https://www.nhs.uk/conditions/allergic-rhinitis/ (accessed 18 November 2026).
12. NHS. *Sinusitis (sinus infection).* https://www.nhs.uk/conditions/sinusitis-sinus-infection/ (accessed 18 November 2026).
13. World Health Organization. *Dengue and severe dengue.* https://www.who.int/news-room/fact-sheets/detail/dengue-and-severe-dengue (accessed 18 November 2026).
14. World Health Organization. *Malaria.* https://www.who.int/news-room/fact-sheets/detail/malaria (accessed 18 November 2026).
15. NHS. *Diabetes.* https://www.nhs.uk/conditions/diabetes/ (accessed 18 November 2026).
16. NHS. *Type 2 diabetes: symptoms.* https://www.nhs.uk/conditions/type-2-diabetes/symptoms/ (accessed 18 November 2026).
17. MedlinePlus. *Diabetes.* https://medlineplus.gov/diabetes.html (accessed 18 November 2026).
18. NHS. *High blood pressure (hypertension).* https://www.nhs.uk/conditions/high-blood-pressure-hypertension/ (accessed 18 November 2026).
19. MedlinePlus. *High Blood Pressure.* https://medlineplus.gov/highbloodpressure.html (accessed 18 November 2026).
20. NHS. *Iron deficiency anaemia.* https://www.nhs.uk/conditions/iron-deficiency-anaemia/ (accessed 18 November 2026).
21. NHS. *Heartburn and acid reflux.* https://www.nhs.uk/conditions/heartburn-and-acid-reflux/ (accessed 18 November 2026).
22. NHS. *Bronchitis.* https://www.nhs.uk/conditions/bronchitis/ (accessed 18 November 2026).
23. NHS. *Tonsillitis.* https://www.nhs.uk/conditions/tonsillitis/ (accessed 18 November 2026).
24. NHS. *Food poisoning.* https://www.nhs.uk/conditions/food-poisoning/ (accessed 18 November 2026).
25. NHS. *Dehydration.* https://www.nhs.uk/conditions/dehydration/ (accessed 18 November 2026).
26. MedlinePlus. *Fever.* https://medlineplus.gov/fever.html (accessed 18 November 2026).
27. NHS. *High temperature (fever) in adults.* https://www.nhs.uk/conditions/fever-in-adults/ (accessed 18 November 2026).
28. NHS. *Chest pain.* https://www.nhs.uk/conditions/chest-pain/ (accessed 18 November 2026).
29. NHS. *Shortness of breath.* https://www.nhs.uk/conditions/shortness-of-breath/ (accessed 18 November 2026).

### 22.2 Technical references

30. W3C. *RDF 1.1 Concepts and Abstract Syntax.* https://www.w3.org/TR/rdf11-concepts/
31. W3C. *RDF 1.1 Turtle.* https://www.w3.org/TR/turtle/
32. W3C. *SPARQL 1.1 Query Language.* https://www.w3.org/TR/sparql11-query/
33. RDFLib documentation. https://rdflib.readthedocs.io/
34. FastAPI documentation. https://fastapi.tiangolo.com/
35. Pydantic documentation. https://docs.pydantic.dev/
36. Cytoscape.js documentation. https://js.cytoscape.org/
37. MDN Web Docs. *WAI-ARIA basics.* https://developer.mozilla.org/en-US/docs/Learn/Accessibility/WAI-ARIA_basics
38. pytest documentation. https://docs.pytest.org/

### 22.3 Project artefacts

39. Project source code: `medical-kg-assistant/`
40. Generated knowledge graph: `backend/knowledge_graph/medical_knowledge.ttl`
41. Data-quality report: output of `python validate_knowledge_base.py`
42. Test report: output of `python -m pytest -q` (83 passed)

---

**End of report.**
