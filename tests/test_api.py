"""API tests using FastAPI's TestClient."""

from __future__ import annotations

import pytest


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["triple_count"] > 1000


def test_meta_contains_disclaimer_and_stats(client):
    payload = client.get("/api/meta").json()
    assert payload["stats"]["diseases"] == 20
    assert payload["stats"]["rules"] >= 15
    assert "Not a Diagnostic Tool" in payload["disclaimer"]["title"]
    assert "does not provide a medical diagnosis" in payload["disclaimer"]["text"]


def test_disease_list_and_detail(client):
    listing = client.get("/api/diseases")
    assert listing.status_code == 200
    assert len(listing.json()) == 20

    detail = client.get("/api/diseases/influenza")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["name"].startswith("Influenza")
    assert payload["symptoms"]
    assert payload["risk_factors"]
    assert payload["consultations"]
    assert payload["sources"]
    assert payload["triples"]


def test_disease_subresources(client):
    symptoms = client.get("/api/diseases/asthma/symptoms").json()
    assert any(item["id"] == "wheezing" for item in symptoms["symptoms"])

    risks = client.get("/api/diseases/asthma/risk-factors").json()
    assert risks["risk_factors"]

    consultations = client.get("/api/diseases/uti/consultations").json()
    assert consultations["consultations"]

    triples = client.get("/api/diseases/influenza/triples").json()
    assert any(t["predicate"] == "hasSymptom" for t in triples["triples"])


def test_unknown_disease_returns_404(client):
    response = client.get("/api/diseases/nonexistent-condition")
    assert response.status_code == 404
    assert "not represented" in response.json()["detail"]


def test_symptoms_endpoints(client):
    listing = client.get("/api/symptoms")
    assert listing.status_code == 200
    assert len(listing.json()) >= 40

    detail = client.get("/api/symptoms/fever")
    assert detail.status_code == 200
    assert detail.json()["diseases"]

    linked = client.get("/api/symptoms/fever/diseases").json()
    assert linked["diseases"]


def test_unknown_symptom_returns_404_with_message(client):
    response = client.get("/api/symptoms/galactic-fever")
    assert response.status_code == 404
    assert "not represented" in response.json()["detail"]


def test_rules_and_sources(client):
    rules = client.get("/api/rules")
    assert rules.status_code == 200
    assert len(rules.json()) >= 15
    assert all(rule["statement"].startswith("IF ") for rule in rules.json())

    sources = client.get("/api/sources").json()
    assert len(sources) >= 10
    assert all(source["url"].startswith("https://") for source in sources)

    safety = client.get("/api/safety-rules").json()
    assert safety
    assert {rule["id"] for rule in safety} >= {"SA-01"}


def test_demo_cases(client):
    demos = client.get("/api/demo-cases").json()
    assert len(demos) >= 3
    for demo in demos:
        assert demo["symptoms"]


def test_analyze_happy_path(client):
    response = client.post(
        "/api/analyze",
        json={"symptoms": ["fever", "cough", "body aches"], "risk_factors": []},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["results"]
    top = payload["results"][0]
    assert top["condition_id"] == "influenza"
    assert top["rule"]["id"] == "R-01"
    assert top["supporting_facts"]
    assert payload["disclaimer"]["title"].startswith("Educational Prototype")


def test_analyze_empty_list_returns_400(client):
    response = client.post("/api/analyze", json={"symptoms": []})
    assert response.status_code == 400
    assert "at least one symptom" in response.json()["detail"]


def test_analyze_unknown_symptom_returns_200_with_unknown_list(client):
    response = client.post("/api/analyze", json={"symptoms": ["unknown-symptom-xyz"]})
    assert response.status_code == 200
    payload = response.json()
    assert payload["results"] == []
    assert payload["unknown_symptoms"] == ["unknown-symptom-xyz"]


def test_analyze_rejects_too_many_symptoms(client):
    response = client.post("/api/analyze", json={"symptoms": ["fever"] * 60})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_analyze_rejects_overlong_names(client):
    response = client.post("/api/analyze", json={"symptoms": ["x" * 120]})
    assert response.status_code == 422


def test_triple_query_subject_and_object(client):
    by_subject = client.post(
        "/api/query", json={"subject": "Influenza", "predicate": "hasSymptom", "object": None}
    )
    assert by_subject.status_code == 200
    objects = {triple["object_id"] for triple in by_subject.json()["triples"]}
    assert {"fever", "cough", "body-aches"} <= objects

    by_object = client.post(
        "/api/query", json={"subject": None, "predicate": "hasSymptom", "object": "Fever"}
    )
    assert by_object.status_code == 200
    subjects = {triple["subject_id"] for triple in by_object.json()["triples"]}
    assert "influenza" in subjects and len(subjects) >= 5


def test_triple_query_requires_at_least_one_field(client):
    response = client.post("/api/query", json={"subject": None, "predicate": None, "object": None})
    assert response.status_code == 400


def test_triple_query_unknown_entity_returns_empty_result(client):
    response = client.post("/api/query", json={"subject": "nonexistent thing", "predicate": None, "object": None})
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_triple_query_invalid_relationship_returns_empty(client):
    response = client.post(
        "/api/query", json={"subject": "influenza", "predicate": "owns", "object": None}
    )
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_natural_language_query(client):
    response = client.post(
        "/api/nlq", json={"question": "Which conditions are associated with fever and cough?"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["interpretation"]["intent"] == "diseases_with_symptoms"
    assert {item["id"] for item in payload["interpretation"]["symptoms"]} == {"fever", "cough"}
    assert payload["answer"]["results"]

    symptoms_of = client.post("/api/nlq", json={"question": "What are the symptoms of influenza?"})
    assert symptoms_of.status_code == 200
    assert symptoms_of.json()["answer"]["type"] == "triples"


def test_natural_language_blank_question_rejected(client):
    response = client.post("/api/nlq", json={"question": "   "})
    assert response.status_code == 422


def test_sparql_select_and_ask(client):
    select = client.post(
        "/api/sparql",
        json={"query": "SELECT ?disease WHERE { ?disease a med:Disease } ORDER BY ?disease"},
    )
    assert select.status_code == 200
    assert select.json()["row_count"] == 20

    ask = client.post(
        "/api/sparql",
        json={"query": "ASK { med:influenza med:hasSymptom med:fever }"},
    )
    assert ask.status_code == 200
    assert ask.json()["boolean"] is True


def test_sparql_write_operations_are_rejected(client):
    response = client.post(
        "/api/sparql",
        json={"query": "INSERT DATA { med:x med:hasSymptom med:fever }"},
    )
    assert response.status_code == 400


def test_sparql_malformed_query_returns_friendly_error(client):
    response = client.post("/api/sparql", json={"query": "SELECT WHERE {"})
    assert response.status_code == 400
    assert "SPARQL" in response.json()["detail"]


def test_graph_endpoint(client):
    overview = client.get("/api/graph")
    assert overview.status_code == 200
    payload = overview.json()
    assert len(payload["nodes"]) >= 80
    assert payload["edges"]

    focused = client.get("/api/graph", params={"focus": "influenza"})
    ids = {node["data"]["id"] for node in focused.json()["nodes"]}
    assert "influenza" in ids and "fever" in ids

    full = client.get("/api/graph", params={"view": "full"})
    assert len(full.json()["nodes"]) > len(payload["nodes"])


def test_search_endpoint(client):
    response = client.get("/api/search", params={"q": "fever"})
    assert response.status_code == 200
    assert response.json()["count"] >= 1

    empty = client.get("/api/search", params={"q": "zzzzzzz"})
    assert empty.status_code == 200
    assert empty.json()["count"] == 0
    assert "not currently represented" in empty.json()["message"]


def test_entity_endpoint(client):
    disease = client.get("/api/entities/asthma")
    assert disease.status_code == 200
    assert disease.json()["type"] == "disease"

    symptom = client.get("/api/entities/wheezing")
    assert symptom.json()["type"] == "symptom"

    missing = client.get("/api/entities/nope")
    assert missing.status_code == 404


def test_stats_endpoint(client):
    stats = client.get("/api/stats").json()
    assert stats["diseases"] == 20
    assert stats["triples"] > stats["relationship_triples"]


def test_frontend_is_served_with_disclaimer(client):
    response = client.get("/")
    assert response.status_code == 200
    text = response.text
    assert "Medical Knowledge Graph" in text
    assert "Not a Diagnostic Tool" in text
    assert "Educational Prototype" in text


def test_error_responses_do_not_leak_tracebacks(client):
    response = client.get("/api/diseases/does-not-exist")
    body = response.text.lower()
    assert "traceback" not in body
    assert "site-packages" not in body


@pytest.mark.parametrize("path", ["/api/diseases", "/api/symptoms", "/api/risk-factors", "/api/specialists"])
def test_list_endpoints_are_json_arrays(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
