# Viva Preparation

**Medical Knowledge Graph and Symptom-Based Reasoning Assistant**

**Group 3** — Awais Khan, M Hassaan Adil

This document contains the questions a teacher is most likely to ask, short answers you can say
out loud, and a demonstration plan. Read the "one-sentence answers" first; they are the core of
the viva.

---

## 1. The project in one minute

> We built an educational prototype that stores medical knowledge as an RDF knowledge graph.
> Conditions are connected to symptoms, risk factors, consultation routes and public sources
> using triples. A user selects symptoms, and a transparent rule engine compares the selection
> with the graph, ranks conditions by knowledge-base overlap, and shows exactly which facts,
> rule and sources produced each result. It is not a diagnostic tool and does not use a
> generative AI model.

### The five-sentence version

1. Medical facts are authored in JSON with a source id for every condition.
2. A build script turns them into RDF/Turtle, including inverse relations.
3. FastAPI loads the graph with RDFLib and exposes query and reasoning services.
4. Named IF/THEN rules and a weighted overlap score produce ranked, labelled matches.
5. Every result shows supporting triples, the rule, the score breakdown and clickable sources.

### The central diagram to draw on a whiteboard

```text
Medical sources → Knowledge graph → Rules → Matching → Explained results
```

---

## 2. Core concepts

### Q1. What is a knowledge graph?

**Answer:** A knowledge graph represents information as entities and relationships between
those entities. In our project, diseases, symptoms, risk factors, specialists and sources are
entities, and they are connected by relationships such as `hasSymptom` and `hasRiskFactor`.

### Q2. What is a triple?

**Answer:** A triple has three parts: subject, predicate and object. For example:

```text
Influenza → hasSymptom → Fever
```

Subject = Influenza, predicate = hasSymptom, object = Fever.

### Q3. What is RDF?

**Answer:** RDF stands for Resource Description Framework. It is a W3C standard for representing
information as triples. Each entity is identified by a URI, which makes the data machine-readable
and mergeable with other RDF data.

### Q4. What is Turtle?

**Answer:** Turtle is a human-readable syntax for writing RDF. It lets us write prefixes and
group several triples about the same subject, which makes the graph easier to read than raw
RDF/XML.

### Q5. What is RDFLib?

**Answer:** RDFLib is a Python library for creating, parsing, querying and serialising RDF
graphs. We use it to load `medical_knowledge.ttl`, traverse relationships and run SPARQL.

### Q6. What is SPARQL?

**Answer:** SPARQL is the standard query language for RDF. It uses triple patterns. For example:

```sparql
SELECT ?symptom WHERE {
  med:influenza med:hasSymptom ?symptom .
}
```

We support read-only `SELECT` and `ASK` queries in the advanced panel.

### Q7. Why did you use a knowledge graph instead of a normal table?

**Answer:** Medical concepts are naturally connected and many-to-many. A condition has many
symptoms, and a symptom can belong to many conditions. A graph represents these relationships
directly, supports flexible traversal and visualisation, and lets us add new relationship types
without redesigning tables.

### Q8. Why did you use RDFLib and Turtle instead of Neo4j?

**Answer:** The project is a small educational prototype. RDFLib plus a Turtle file needs no
database server, is easy to inspect, supports SPARQL and runs on any student laptop. Neo4j would
add installation and operational complexity without a clear benefit at this scale.

### Q9. What is an ontology?

**Answer:** An ontology defines the classes and relationships in a domain. Ours defines
`Disease`, `Symptom`, `RiskFactor`, `Specialist` and `Source`, plus properties such as
`hasSymptom`, `hasRiskFactor`, `recommendedConsultation` and `hasSource`.

### Q10. What is a namespace?

**Answer:** A namespace is a URI prefix that keeps entity names unique. We use
`https://medkg.group3.edu/ontology#`, shortened to `med:` in Turtle and SPARQL.

---

## 3. Data and provenance

### Q11. Where did the medical facts come from?

**Answer:** From official public pages: NHS condition pages, WHO fact sheets for dengue and
malaria, and MedlinePlus pages from the US National Library of Medicine. Each condition stores
the ids of the sources that support it.

### Q12. Did you invent any medical facts?

**Answer:** No. We only added relationships we could support from those public pages. When a
fact could not be confidently supported, we left it out. The source list and access dates are
stored in `data/sources.json` and in the graph.

### Q13. Why did you not use CDC?

**Answer:** We tried, but CDC pages returned HTTP 403 to our automated checks during
development. We chose to store only sources we could verify reliably. This is a practical
decision, not a comment on CDC content.

### Q14. How do you prove a relationship is sourced?

**Answer:** Every condition has `hasSource` triples linking it to source entities. Each source
has a publisher, URL, access date and a description of what it supports. The UI shows these as
clickable source chips, and the validator checks that the source ids exist and the URLs are
HTTPS.

### Q15. What is the difference between a source-supported fact and generated reasoning?

**Answer:** A source-supported fact is stored in the graph, for example
`Asthma → hasSymptom → Wheezing`. Generated reasoning is the ranking, match level and rule
outcome produced by comparing the user's selection with the graph. The second is derived and is
never presented as a medical fact or diagnosis.

### Q16. How did you decide which symptoms belong to a condition?

**Answer:** We used the symptom lists on the official condition pages, choosing the common and
clearly described symptoms. We did not add a symptom just to make a condition look stronger. The
`supports` field on each source records what the page was used for.

### Q17. Why do symptoms have weights?

**Answer:** Not every symptom is equally informative. Wheezing or burning urination is more
specific than fatigue or headache. Weights between 1.0 and 2.0 give slightly more influence to
specific symptoms without turning the score into a probability.

### Q18. What is a risk factor, and how is it different from a symptom?

**Answer:** A risk factor is something associated with a higher chance of a condition in a
population, such as smoking or pregnancy. A symptom is something a person experiences. A risk
factor is not evidence that the person has the condition, so it only adds a small, clearly
labelled bonus in our score.

---

## 4. Reasoning and rules

### Q19. What is reasoning?

**Answer:** Reasoning means applying logical rules to known facts to derive a conclusion. In our
system, the facts are the selected symptoms plus the graph, the rules are named IF/THEN patterns,
and the conclusion is a ranked list of possible knowledge-base matches.

### Q20. Show me a rule.

**Answer:**

```text
R-01
IF Fever AND Cough AND Body Aches
THEN Influenza may be consistent with the reported symptoms.
```

It is stored in `data/rules.json`, validated against the graph at startup, and rendered from the
API in the interface.

### Q21. Where are the rules stored?

**Answer:** In `data/rules.json`, separate from Python code and separate from the frontend. That
means a rule can be read, reviewed and explained without reading the engine code.

### Q22. How does a rule fire?

**Answer:** The engine compares the rule's conditions with the canonical symptom ids the user
reported. If the number of matches reaches the rule's `min_conditions`, the rule is satisfied.
The engine keeps the strongest satisfied rule for each condition.

### Q23. What is `min_conditions` for?

**Answer:** It allows flexible rules. R-21 says "at least 2 of nasal congestion, sore throat and
sneezing" rather than requiring all three. This demonstrates partial rule satisfaction.

### Q24. What happens if two rules target the same condition?

**Answer:** The engine keeps the rule with the higher bonus, using the number of matched
conditions as a tie-breaker. Only one rule is shown per result, so the explanation stays clear.

### Q25. Why are some rules deliberately weak?

**Answer:** To teach that a rule firing is not proof. R-14 links headache, dizziness and blurred
vision to hypertension, but hypertension usually has no symptoms and is detected by measuring
blood pressure. The rule's caution text says this explicitly. It shows why weak evidence must
not be read as a diagnosis.

### Q26. Do the rules diagnose?

**Answer:** No. Every generated statement says the condition "may be consistent with the
reported symptoms". A rule adds a bounded amount of support to an overlap score; it never states
that a person has the condition.

### Q27. How many rules are there?

**Answer:** 22 reasoning rules, R-01 to R-22. They cover all 20 conditions, including two
flexible rules and low-strength teaching rules. There are also 5 safety rules, SA-01 to SA-05.

---

## 5. Scoring and matching

### Q28. How is the match percentage calculated?

**Answer:**

```text
0.50 × weighted symptom-profile coverage
+ 0.35 × share of the user's selected symptoms explained
+ rule support
+ up to 0.05 risk-factor bonus
```

Coverage is weighted by symptom specificity. The result is capped at 99% and shown as a whole
number.

### Q29. Is the percentage a probability?

**Answer:** No. It measures overlap between the entered symptoms and the symptoms represented in
our knowledge graph. It is not calibrated against patients and says nothing about the chance
that a person has the condition. The UI states this directly under the score.

### Q30. Why do you use two coverage components?

**Answer:** The first asks "how much of this condition's known profile did the user report?" The
second asks "how much of what the user reported can this condition explain?" Using both avoids
favouring a condition with a very short symptom list or a condition that matches only one of many
selected symptoms.

### Q31. Why is the minimum two matched symptoms?

**Answer:** A single shared symptom such as fever or fatigue is extremely common and would
produce many misleading matches. Requiring two reduces noise. Single-symptom overlaps are still
shown, but in a separate section labelled weak.

### Q32. What are the match levels?

**Answer:**

| Level | Requirement |
|---|---|
| Strong | ≥ 2 matched symptoms and score ≥ 62% |
| Moderate | ≥ 2 matched symptoms and score ≥ 42% |
| Limited | ≥ 2 matched symptoms, or a named rule fired |
| Weak | exactly 1 matched symptom, shown separately |

### Q33. What is the difference between reported, unreported and unknown symptoms?

**Answer:**

- **Reported:** explicitly selected by the user.
- **Unreported:** recorded for the condition but not selected. We do not treat these as absent.
- **Unknown:** not represented in the knowledge base at all. We list them as ignored.

This distinction is important because a user may simply not have mentioned a symptom.

### Q34. Why can several conditions match the same symptoms?

**Answer:** Because symptom overlap is real. Fever and cough occur in influenza, COVID-19,
pneumonia, bronchitis and others. The system ranks and explains the overlap rather than
pretending there is one answer.

### Q35. What does the risk-factor bonus do?

**Answer:** It adds at most 0.05 to the score, 0.025 per reported risk factor linked to the
condition. It is small on purpose because a risk factor is not a symptom. The UI marks which
risk factors the user reported.

### Q36. Is the scoring clinically validated?

**Answer:** No. It is a transparent educational heuristic. Clinical use would require expert
review, calibration and validation against real outcomes, which is outside the scope of a course
prototype.

---

## 6. Explainability and safety

### Q37. Why are explanations important?

**Answer:** They make the system transparent and educational. The user can see which facts
matched, which rule fired, how the score was composed and where the facts came from. Without
that, a percentage would be a black box.

### Q38. What does a result card show?

**Answer:** The condition, match level, percentage, matching symptoms, other recorded symptoms,
risk factors, usual consultation route, a plain-language explanation, supporting RDF triples,
the rule applied, the score breakdown and clickable sources.

### Q39. How does the system handle emergencies?

**Answer:** Five safety rules run on every analysis. For example, SA-02 fires for chest pain with
shortness of breath, and SA-01 fires for bluish lips, confusion or fainting. They show general
advice to seek emergency care immediately. They do not triage or diagnose.

### Q40. Why do you say "may be consistent with" instead of "you have"?

**Answer:** Because the system cannot diagnose. "May be consistent with" accurately describes a
comparison between selected symptoms and a limited knowledge base. It avoids giving false
certainty and is checked by a test that rejects diagnostic phrasing.

### Q41. What happens if the user selects nothing?

**Answer:** The frontend shows "Please select at least one symptom before analysis", and the API
returns HTTP 400 with the same friendly message. Nothing crashes.

### Q42. What happens with an unknown symptom?

**Answer:** The resolver cannot map it, so it is returned in `unknown_symptoms`. The UI shows an
informational notice saying it is not represented in the knowledge base and was ignored. It is
not silently treated as a match.

### Q43. What about privacy?

**Answer:** The system does not ask for a name, phone number, email, address or medical record
number. Symptom selections are processed in memory and are not written to a database or
application log. There are no cookies, analytics or third-party scripts.

### Q44. What are the main limitations?

**Answer:** A small knowledge base, simplified rules, symptom overlap, no examination or tests,
no full patient history, no clinical validation, English only, and no probability claim. The
About page and report list these openly.

---

## 7. Architecture and implementation

### Q45. Why FastAPI?

**Answer:** It is small, typed, fast and generates interactive API documentation automatically
at `/docs`. Pydantic gives us request validation and friendly error messages with little code.

### Q46. Why vanilla JavaScript instead of React?

**Answer:** The interface is a single-page application with six views. Vanilla JavaScript keeps
the project easy to run with no build step and easy to explain in a viva. React would add tooling
without a clear benefit for this scope.

### Q47. Why Cytoscape.js?

**Answer:** It is a mature graph visualisation library with layouts, styling, selection and
zooming. We vendored it locally so the demo does not depend on a CDN or internet access.

### Q48. How does the frontend get data?

**Answer:** It calls the REST API with `fetch`. When served by FastAPI it uses same-origin
`/api`; when opened with `file://` it falls back to `http://127.0.0.1:8000/api`, and CORS is
enabled for that demo case.

### Q49. How is the graph loaded?

**Answer:** `get_knowledge_base()` is cached with `lru_cache`, so the Turtle file is parsed once
per process. The loader builds typed dictionaries for diseases, symptoms, risk factors,
specialists and sources, then validates that every disease has symptoms and sources.

### Q50. What happens if the graph fails to load?

**Answer:** The application logs the error for the developer, keeps the API process running and
returns a 503 with "Knowledge base unavailable. Please restart the application or check the
configuration." The frontend shows a friendly message with the command to rebuild the graph.

### Q51. How do you stop Python tracebacks reaching users?

**Answer:** FastAPI exception handlers convert validation errors and unexpected exceptions into
JSON messages. The full traceback is logged server-side only. Tests check that error responses do
not contain "traceback" or "site-packages".

### Q52. How is the Turtle file kept consistent with the JSON?

**Answer:** The JSON is the authoring source. `scripts/build_kg.py` regenerates the Turtle file
and re-parses it before reporting success. The validator then compares counts and relationships
between JSON and the loaded graph, and reports a mismatch with the instruction to rebuild.

### Q53. What is the role of the natural-language box?

**Answer:** It is a deterministic keyword and entity parser. It extracts a small set of intents —
symptoms of a condition, risk factors, consultation route, sources, conditions for symptoms,
entity information — and then calls the normal query or reasoning services. It does not use an
LLM and cannot create medical facts.

### Q54. Why did you not use an LLM?

**Answer:** The project's goal is transparency and knowledge representation. An LLM would make
the reasoning harder to verify and could produce unsupported medical statements. Our parser is
reproducible: the same question always produces the same interpretation, and the graph remains
the only source of medical answers.

### Q55. Which API endpoints are most important?

**Answer:** `POST /api/analyze` for analysis, `GET /api/diseases/{id}` for entity details,
`POST /api/query` for triple patterns, `GET /api/graph` for visualisation, `GET /api/rules` for
transparency and `POST /api/sparql` for advanced querying. `/api/health` is used to check the
graph loaded.

### Q56. How did you test it?

**Answer:** 83 pytest tests in three files. Knowledge-graph tests check RDF validity, counts,
provenance and inverse relations. Reasoning tests check known patterns, edge cases, safety
alerts, determinism and non-diagnostic language. API tests check endpoints, validation, errors,
triple queries, NLQ, SPARQL and the frontend disclaimer. A separate validator checks data
quality, duplicate triples and optionally live URLs.

---

## 8. Comparison and critique

### Q57. Is this an AI doctor?

**Answer:** No. It is an educational decision-support prototype. It uses a structured knowledge
graph and transparent rules, has not been clinically validated and does not diagnose patients.

### Q58. What is the difference between a medical diagnosis and your system?

**Answer:** A diagnosis requires professional clinical assessment and may involve history,
physical examination, laboratory tests, imaging and follow-up. Our system only compares
user-selected symptoms with a limited educational knowledge base and explains the overlap.

### Q59. How is this better than a search engine?

**Answer:** A search engine returns pages. Our system returns structured, ranked relationships
with explicit rules, supporting triples, score components and provenance, and it can be queried
as a graph or with SPARQL. It is also reproducible and inspectable.

### Q60. How is this better than a black-box classifier?

**Answer:** It is not necessarily more accurate — we make no accuracy claim. It is more
explainable: every result can be traced to named facts and rules, and the system cannot silently
learn a spurious correlation.

### Q61. What would a clinician criticise?

**Answer:** That 20 conditions are too few, that symptom presence alone ignores severity and
duration, that the rules are simplified, and that the mappings need expert review. We agree, and
those points are stated as limitations and future work.

### Q62. What would you improve first with more time?

**Answer:** Expert review of the medical mappings, then expanding the knowledge base, then adding
duration and severity to the rules. A larger ontology and a triple store would come after the
content is clinically reviewed.

### Q63. Could this be misused?

**Answer:** Any health information can be misused. We reduce the risk with prominent
non-diagnostic labelling, non-definitive language, emergency advice, no personal data collection
and no prescriptive output. It is still not suitable for real medical decisions.

### Q64. What did you learn?

**Answer:** How to model a domain as a graph, how to query RDF with SPARQL, how to design
explainable rules, how to separate facts from derived reasoning, and how much care is needed
when building anything related to health.

---

## 9. Quick definitions to memorise

| Term | One-line definition |
|---|---|
| Knowledge graph | Entities plus typed relationships, stored as a graph |
| Triple | Subject, predicate, object |
| RDF | W3C standard for triples with URI identifiers |
| Turtle | Readable text syntax for RDF |
| SPARQL | Query language for RDF |
| RDFLib | Python library for RDF graphs |
| Ontology | Definition of classes and relationships in a domain |
| Namespace | URI prefix that keeps names unique |
| Rule | IF/THEN pattern applied to known facts |
| Inference | Deriving new statements from existing facts and rules |
| Provenance | Where a fact came from |
| Explainability | Ability to show why a result was produced |
| Match level | Strong / moderate / limited / weak overlap label |
| Pydantic | Python library for data validation using type hints |
| FastAPI | Python web framework for typed REST APIs |
| Cytoscape.js | JavaScript library for interactive graph visualisation |

---

## 10. Demonstration plan (10 minutes)

### Before the demo

1. Activate the virtual environment.
2. Run `python validate_knowledge_base.py` and leave the output visible.
3. Run `python -m pytest -q` and leave the output visible.
4. Start `uvicorn backend.main:app --reload`.
5. Open <http://127.0.0.1:8000/>.

### During the demo

| Minute | Action | What to say |
|---|---|---|
| 0–1 | Home page | "This is an educational prototype, not a diagnostic tool. The counts come from the loaded graph." |
| 1–2 | Demo 1 | "Influenza is a strong knowledge-base match because four recorded symptoms were reported. R-01 fired." |
| 2–3 | Expand triples and score | "These are the exact triples and the component breakdown. The percentage is overlap, not probability." |
| 3–4 | Demo 2 and 3 | "Asthma and UTI show that the same engine handles different symptom patterns." |
| 4–5 | Safety | Select chest pain and shortness of breath. "SA-02 shows an emergency advisory. The system does not triage." |
| 5–6 | Explorer | Search influenza, click the node, show details, run a triple query. |
| 6–7 | Question box | Ask "Which conditions are associated with fever and cough?" Show the interpretation chips. |
| 7–8 | Rules page | Show R-01 and the deliberately weak R-14 with its caution. |
| 8–9 | Sources page | Open an NHS or WHO link. "These are real public sources with access dates." |
| 9–10 | Tests and validator | "83 tests pass and the data validator reports no errors." |

### Likely interruptions and how to handle them

- **"Is this accurate?"** — "We make no accuracy claim. It is an educational overlap comparison,
  not a validated diagnostic model."
- **"Why did COVID-19 also appear?"** — "Because symptom overlap is real. The result card shows
  which symptoms matched and which rule fired."
- **"What if I select only fever?"** — "It is shown as a weak single-symptom overlap, not a
  condition match, because one common symptom is not enough evidence."
- **"Can it diagnose me?"** — "No. It has no examination, tests, history or clinical validation,
  and it is explicitly labelled as non-diagnostic."
- **"Why is the score 72% and not a probability?"** — "It is a weighted overlap between your
  selection and the graph. It has not been calibrated against patient data."

---

## 11. Code map for questions

| If asked about... | Open... |
|---|---|
| Ontology and triples | `backend/knowledge_graph/medical_knowledge.ttl` |
| JSON → Turtle generation | `scripts/build_kg.py` |
| Loading and querying the graph | `backend/knowledge_graph/graph_loader.py` |
| Rule format and firing | `data/rules.json`, `backend/reasoning/rules.py` |
| Score calculation | `backend/reasoning/reasoning_engine.py` |
| Explanation wording | `backend/services/explanation_service.py` |
| API endpoints | `backend/api/routes.py` |
| Request validation | `backend/models/schemas.py` |
| Natural-language parser | `backend/services/nlp_service.py` |
| Frontend behaviour | `frontend/app.js` |
| Styling and responsiveness | `frontend/style.css` |
| Tests | `tests/` |
| Data-quality checks | `validate_knowledge_base.py` |

---

## 12. Numbers to remember

| Item | Value |
|---|---|
| Conditions | 20 |
| Symptoms | 66 |
| Risk factors | 41 |
| Specialists | 11 |
| Sources | 29 |
| Reasoning rules | 22 |
| Safety rules | 5 |
| Demo cases | 5 |
| RDF triples | 1,720 |
| Medical relationship triples | 627 |
| Automated tests | 83 |
| Strong threshold | 62% |
| Moderate threshold | 42% |
| Minimum matched symptoms | 2 |
| Rule support range | 0.05–0.15 |
| Risk-factor bonus cap | 0.05 |
| Source access date | 18 November 2026 |

---

## 13. Final checklist before the viva

- [ ] I can explain what a triple is and give two examples.
- [ ] I can explain why a graph suits medical relationships.
- [ ] I can show where the rules live and read one aloud.
- [ ] I can explain the scoring formula without notes.
- [ ] I can explain why the percentage is not a probability.
- [ ] I can explain the difference between reported, unreported and unknown symptoms.
- [ ] I can demonstrate the triples, rule and sources on a result card.
- [ ] I can demonstrate the graph explorer and one triple query.
- [ ] I can explain the safety rules and why they exist.
- [ ] I can state three limitations honestly.
- [ ] I can run the validator and the test suite.
- [ ] I can explain that there is no LLM in the reasoning path.

---

## 14. If you get stuck

Use one of these sentences and then point at the screen:

- "The graph stores the facts; the engine only compares and ranks them."
- "This result is a knowledge-base match, not a diagnosis."
- "The rule is stored in `data/rules.json`, so it can be reviewed without reading code."
- "The source link shows where the relationship came from."
- "That is a limitation we state openly in the report."

It is better to state a limitation clearly than to overclaim. The project is designed so that
honesty about scope is part of the result, not a weakness in the demonstration.
