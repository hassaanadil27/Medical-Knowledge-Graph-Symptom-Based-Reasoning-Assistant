"""Tests for the RDF knowledge graph and its source provenance."""

from __future__ import annotations

import pytest
from rdflib import Graph

from backend import config
from backend.knowledge_graph.graph_loader import MED


def test_turtle_file_parses_with_rdflib():
    graph = Graph()
    graph.parse(config.KG_FILE, format="turtle")
    assert len(graph) > 1000


def test_expected_entity_counts(services):
    kb = services.kb
    assert len(kb.diseases) == 20
    assert len(kb.symptoms) >= 40
    assert len(kb.risk_factors) >= 20
    assert len(kb.specialists) >= 8
    assert len(kb.sources) >= 10


def test_every_disease_has_symptoms_and_sources(services):
    for disease in services.kb.diseases.values():
        assert disease.symptom_ids, f"{disease.id} has no symptoms"
        assert disease.source_ids, f"{disease.id} has no sources"
        assert disease.definition, f"{disease.id} has no definition"
        for symptom_id in disease.symptom_ids:
            assert symptom_id in services.kb.symptoms


def test_every_disease_source_is_registered_and_https(services):
    for disease in services.kb.diseases.values():
        for source_id in disease.source_ids:
            assert source_id in services.kb.sources, f"Unknown source {source_id}"
            assert services.kb.sources[source_id].url.startswith("https://")


def test_source_urls_are_unique_and_dated(services):
    urls = [source.url for source in services.kb.sources.values()]
    assert len(urls) == len(set(urls))
    for source in services.kb.sources.values():
        assert source.accessed, f"{source.id} has no access date"
        assert source.publisher


def test_known_triples_are_present(services):
    kb = services.kb
    assert "fever" in kb.diseases["influenza"].symptom_ids
    assert "cough" in kb.diseases["influenza"].symptom_ids
    assert "body-aches" in kb.diseases["influenza"].symptom_ids
    assert "wheezing" in kb.diseases["asthma"].symptom_ids
    assert "shortness-of-breath" in kb.diseases["asthma"].symptom_ids
    assert "pulmonologist" in kb.diseases["asthma"].consultation_ids
    assert "burning-urination" in kb.diseases["uti"].symptom_ids
    assert "frequent-urination" in kb.diseases["uti"].symptom_ids


def test_inverse_relations_are_consistent(services):
    kb = services.kb
    for disease in kb.diseases.values():
        for symptom_id in disease.symptom_ids:
            assert disease.id in kb.symptoms[symptom_id].disease_ids
        for risk_id in disease.risk_factor_ids:
            assert disease.id in kb.risk_factors[risk_id].disease_ids
        for specialist_id in disease.consultation_ids:
            assert disease.id in kb.specialists[specialist_id].disease_ids


def test_relationship_triples_are_source_supported(services):
    """Every medical relationship should belong to a disease with a source."""
    kb = services.kb
    disease_uris = {kb.uri(did) for did in kb.diseases}
    for subject, predicate, obj in kb.graph:
        if predicate == MED.hasSymptom:
            assert subject in disease_uris, "hasSymptom must start from a disease"
    assert len(kb.all_triples()) > 400


def test_no_duplicate_entity_ids(services):
    kb = services.kb
    all_ids = [
        *kb.diseases,
        *kb.symptoms,
        *kb.risk_factors,
        *kb.specialists,
        *kb.sources,
    ]
    assert len(all_ids) == len(set(all_ids))


def test_symptom_weights_are_bounded(services):
    for symptom in services.kb.symptoms.values():
        assert 0.5 <= symptom.weight <= 3.0, f"Unexpected weight for {symptom.id}"


def test_symptom_aliases_resolve(services):
    kb = services.kb
    assert kb.resolve_symptom("high temperature") == "fever"
    assert kb.resolve_symptom("Body Aches") == "body-aches"
    assert kb.resolve_symptom("burning when peeing") == "burning-urination"
    assert kb.resolve_symptom("definitely-not-a-symptom") is None


def test_triple_pattern_query(services):
    kb = services.kb
    results = kb.query_triples(predicate="hasSymptom", obj="Fever")
    subjects = {triple["subject_id"] for triple in results}
    assert len(subjects) >= 5
    assert "influenza" in subjects

    results = kb.query_triples(subject="Influenza", predicate="hasSymptom")
    objects = {triple["object_id"] for triple in results}
    assert {"fever", "cough", "body-aches"} <= objects


def test_graph_elements_shape(services):
    graph = services.kb.graph_elements()
    assert graph["nodes"]
    assert graph["edges"]
    for node in graph["nodes"]:
        assert {"id", "label", "type"} <= set(node["data"])
    for edge in graph["edges"]:
        assert {"source", "target", "label"} <= set(edge["data"])


def test_focused_graph_contains_focus_and_neighbours(services):
    graph = services.kb.graph_elements(focus="influenza")
    ids = {node["data"]["id"] for node in graph["nodes"]}
    assert "influenza" in ids
    assert "fever" in ids
    assert "general-practitioner" in ids
    assert any("focus" in node["classes"] for node in graph["nodes"])


def test_unknown_disease_detail_returns_none(services):
    assert services.kb.disease_detail("not-a-disease") is None
    assert services.kb.entity_detail("not-an-entity") is None


@pytest.mark.parametrize(
    "disease_id",
    ["common-cold", "influenza", "covid-19", "pneumonia", "asthma", "dengue", "malaria", "diabetes"],
)
def test_key_diseases_have_sufficient_detail(services, disease_id):
    detail = services.kb.disease_detail(disease_id)
    assert detail is not None
    assert detail["symptoms"]
    assert detail["risk_factors"]
    assert detail["consultations"]
    assert detail["sources"]
    assert detail["triples"]
