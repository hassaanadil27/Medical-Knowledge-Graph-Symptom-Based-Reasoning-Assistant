"""Tests for the rule-based reasoning engine and its safety behaviour."""

from __future__ import annotations

import pytest


def result_for(analysis, condition_id):
    return next(
        (item for item in analysis["results"] if item["condition_id"] == condition_id),
        None,
    )


def test_flu_symptoms_match_influenza(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches", "fatigue"])
    influenza = result_for(analysis, "influenza")
    assert influenza is not None, "Influenza should appear for the classic flu triad"
    assert influenza["match_level_key"] == "strong"
    assert influenza["rule"]["id"] == "R-01"
    assert {item["id"] for item in influenza["matched_symptoms"]} >= {
        "fever",
        "cough",
        "body-aches",
    }
    assert analysis["results"][0]["condition_id"] == "influenza"


def test_supporting_facts_are_real_triples(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches"])
    influenza = result_for(analysis, "influenza")
    facts = {(fact["subject_id"], fact["predicate"], fact["object_id"]) for fact in influenza["supporting_facts"]}
    assert ("influenza", "hasSymptom", "fever") in facts
    assert ("influenza", "hasSymptom", "cough") in facts
    assert ("influenza", "hasSymptom", "body-aches") in facts


def test_asthma_rule_fires(services):
    analysis = services.engine.analyze(["wheezing", "shortness of breath"])
    asthma = result_for(analysis, "asthma")
    assert asthma is not None
    assert asthma["rule"]["id"] == "R-02"
    assert asthma["match_level_key"] == "strong"


def test_uti_rule_fires(services):
    analysis = services.engine.analyze(["burning urination", "frequent urination"])
    uti = result_for(analysis, "uti")
    assert uti is not None
    assert uti["rule"]["id"] == "R-03"


def test_migraine_rule_fires(services):
    analysis = services.engine.analyze(["headache", "light sensitivity", "nausea"])
    migraine = result_for(analysis, "migraine")
    assert migraine is not None
    assert migraine["rule"]["id"] == "R-07"


def test_dehydration_and_gastroenteritis_can_both_match(services):
    analysis = services.engine.analyze(
        [
            "diarrhea",
            "vomiting",
            "abdominal pain",
            "dehydration signs",
            "increased thirst",
            "dizziness",
        ]
    )
    ids = {item["condition_id"] for item in analysis["results"]}
    assert "gastroenteritis" in ids
    assert "dehydration" in ids


def test_empty_input_does_not_crash_and_returns_no_results(services):
    analysis = services.engine.analyze([])
    assert analysis["results"] == []
    assert analysis["weak_matches"] == []
    assert analysis["reported_symptoms"] == []
    assert "No recognised symptoms" in analysis["summary_text"]


def test_unknown_symptom_is_reported_not_matched(services):
    analysis = services.engine.analyze(["unobtainium fever syndrome"])
    assert analysis["results"] == []
    assert "unobtainium fever syndrome" in analysis["unknown_symptoms"]
    assert analysis["summary_text"]


def test_mixed_known_and_unknown_symptoms(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches", "wibble"])
    assert "wibble" in analysis["unknown_symptoms"]
    assert len(analysis["reported_symptoms"]) == 3
    assert result_for(analysis, "influenza") is not None


def test_single_symptom_is_not_presented_as_a_condition_match(services):
    analysis = services.engine.analyze(["fever"])
    assert analysis["results"] == []
    assert analysis["weak_matches"], "A single symptom should be shown as a weak overlap"
    for weak in analysis["weak_matches"]:
        assert weak["match_level_key"] == "weak"
        assert weak["matched_count"] == 1


def test_scores_are_bounded_and_labelled_as_overlap_not_probability(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches", "fatigue"])
    assert analysis["results"]
    for result in analysis["results"]:
        assert 0 <= result["match_score"] <= 1
        assert 0 <= result["match_percent"] <= 100
        assert "not a probability" in result["explanation"].lower()
        assert "not a probability" in analysis["matching_method"]["score_meaning"].lower()


def test_no_definitive_diagnosis_language(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches"])
    forbidden = ["you have ", "you are suffering", "you definitely", "confirmed diagnosis"]
    for result in analysis["results"]:
        text = " ".join(
            [
                result["explanation"],
                result["why"],
                result["match_level"],
                result["note"],
            ]
        ).lower()
        for phrase in forbidden:
            assert phrase not in text


def test_missing_symptoms_are_listed_but_not_called_absent(services):
    analysis = services.engine.analyze(["fever", "cough"])
    influenza = result_for(analysis, "influenza")
    assert influenza is not None
    missing_ids = {item["id"] for item in influenza["unreported_symptoms"]}
    assert "body-aches" in missing_ids
    assert "not" in analysis["matching_method"]["missing_information"].lower()
    assert "absent" in analysis["matching_method"]["missing_information"].lower()


def test_risk_factors_are_reported_and_add_small_support(services):
    baseline = services.engine.analyze(["high fever", "eye pain", "joint pain", "rash"])
    with_risk = services.engine.analyze(
        ["high fever", "eye pain", "joint pain", "rash"],
        ["mosquito exposure", "travel to a tropical or endemic area"],
    )
    dengue_base = result_for(baseline, "dengue")
    dengue_risk = result_for(with_risk, "dengue")
    assert dengue_base and dengue_risk
    assert dengue_risk["matched_risk_factors"]
    assert dengue_risk["score_components"]["risk_bonus"] > 0
    assert dengue_risk["match_score"] >= dengue_base["match_score"]
    assert dengue_risk["match_score"] - dengue_base["match_score"] <= 0.05 + 1e-9


def test_unknown_risk_factor_is_reported(services):
    analysis = services.engine.analyze(["fever", "cough", "body aches"], ["being a martian"])
    assert "being a martian" in analysis["unknown_risk_factors"]


def test_emergency_alert_for_red_flag_symptom(services):
    analysis = services.engine.analyze(["bluish lips", "shortness of breath"])
    levels = {alert["level"] for alert in analysis["safety_alerts"]}
    assert "emergency" in levels
    assert analysis["emergency_symptoms"]


def test_chest_pain_with_breathlessness_triggers_emergency_advisory(services):
    analysis = services.engine.analyze(["chest pain", "shortness of breath"])
    ids = {alert["id"] for alert in analysis["safety_alerts"]}
    assert "SA-02" in ids


def test_rules_are_loaded_separately_and_valid(services):
    rules = services.rules.rules
    assert len(rules) >= 15
    for rule in rules:
        assert rule.target in services.kb.diseases
        assert rule.conditions
        assert 1 <= rule.min_conditions <= len(rule.conditions)
        assert rule.id.startswith("R-")


def test_rule_does_not_fire_without_minimum_conditions(services):
    # R-01 needs fever + cough + body aches; only two are present.
    matches = {match.rule.id: match for match in services.rules.evaluate(["fever", "cough"])}
    assert matches["R-01"].satisfied is False
    assert matches["R-01"].matched_count == 2


def test_flexible_rule_uses_min_conditions(services):
    # R-21 is a 2-of-3 rule. Rule evaluation takes canonical symptom ids; the
    # reasoning engine resolves user-facing names before calling it.
    matches = {match.rule.id: match for match in services.rules.evaluate(["nasal-congestion", "sneezing"])}
    assert matches["R-21"].satisfied is True
    assert matches["R-21"].rule.min_conditions == 2


def test_reasoning_is_deterministic(services):
    first = services.engine.analyze(["fever", "cough", "body aches", "fatigue"])
    second = services.engine.analyze(["fever", "cough", "body aches", "fatigue"])
    assert [(r["condition_id"], r["match_score"]) for r in first["results"]] == [
        (r["condition_id"], r["match_score"]) for r in second["results"]
    ]


def test_duplicate_symptoms_are_deduplicated(services):
    analysis = services.engine.analyze(["fever", "fever", "Fever", "cough"])
    assert len(analysis["reported_symptoms"]) == 2


def test_every_result_has_an_explanation_and_a_source(services):
    analysis = services.engine.analyze(["fever", "cough", "fatigue", "headache"])
    for result in analysis["results"]:
        assert result["explanation"]
        assert result["why"]
        assert result["sources"], f"{result['condition_id']} has no source in the result"


@pytest.mark.parametrize(
    "symptoms,expected",
    [
        (["runny nose", "sneezing", "sore throat"], "common-cold"),
        (["heartburn", "regurgitation"], "gerd"),
        (["increased thirst", "frequent urination", "weight loss"], "diabetes"),
        (["sore throat", "difficulty swallowing", "white patches on tonsils"], "tonsillitis"),
    ],
)
def test_expected_conditions_appear(services, symptoms, expected):
    analysis = services.engine.analyze(symptoms)
    assert result_for(analysis, expected) is not None
