"""Turn structured reasoning output into clear, non-diagnostic explanations."""

from __future__ import annotations

from typing import Any, Iterable


def list_phrase(names: Iterable[str]) -> str:
    """Join names naturally: 'A', 'A and B', 'A, B and C'."""
    items = [name for name in names if name]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def triple_sentence(triple: dict[str, Any]) -> str:
    return f"{triple['subject']} {triple['predicate']} {triple['object']}."


def build_why(
    condition_name: str,
    matched_names: list[str],
    known_symptom_count: int,
    reported_count: int,
    rule: dict[str, Any] | None,
    risk_factor_names: list[str],
) -> str:
    """Explain, in plain language, which facts produced this result."""
    if not matched_names:
        return (
            f"No symptom recorded for {condition_name} in the knowledge base was reported, "
            "so this condition was not included in the results."
        )

    sentences = [
        f"{len(matched_names)} of the {known_symptom_count} symptoms recorded for "
        f"{condition_name} in the knowledge base were reported: {list_phrase(matched_names)}."
    ]
    if reported_count:
        share = round(100 * len(matched_names) / reported_count)
        sentences.append(
            f"These symptoms cover {share}% of the symptoms you selected, which is used only "
            "as a measure of overlap."
        )
    if rule:
        sentences.append(
            f"Reasoning rule {rule['id']} was satisfied, so the rule adds explicit support."
        )
    else:
        sentences.append(
            "No named reasoning rule was fully satisfied, so this result rests on symptom "
            "overlap alone."
        )
    if risk_factor_names:
        sentences.append(
            "You also reported risk factors that the knowledge base associates with this "
            f"condition: {list_phrase(risk_factor_names)}."
        )
    sentences.append(
        "This is a knowledge-base match, not a probability that the condition is present."
    )
    return " ".join(sentences)


def build_result_explanation(
    condition_name: str,
    matched_names: list[str],
    rule: dict[str, Any] | None,
    match_level: str,
    score_percent: int,
) -> str:
    """Short paragraph shown at the top of every result card."""
    if matched_names:
        opening = (
            f"{condition_name} is one condition that shares some of the symptoms entered "
            f"({list_phrase(matched_names)})."
        )
    else:
        opening = f"{condition_name} is listed in the knowledge base but matched no entered symptom."

    if rule:
        reasoning = (
            f"The knowledge-base overlap score is {score_percent}% ({match_level}), and rule "
            f"{rule['id']} was applied. The rule checks a pattern of symptoms; it does not "
            "confirm a diagnosis."
        )
    else:
        reasoning = (
            f"The knowledge-base overlap score is {score_percent}% ({match_level}). No named "
            "rule was satisfied, so the result is based only on the symptom overlap shown "
            "below."
        )
    closing = (
        "This is a knowledge-base match, not a probability that the condition is present."
    )
    return f"{opening} {reasoning} {closing}"


def format_score_breakdown(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Explain each component of the transparent score."""
    components = result["score_components"]
    matched = result["matched_symptoms"]
    rule = result.get("rule")
    risk_matches = result.get("matched_risk_factors", [])

    rows = [
        {
            "label": "Symptom-profile coverage",
            "weight": 50,
            "value_percent": round(100 * components["kb_coverage"]),
            "detail": (
                f"{len(matched)} of {result['known_symptom_count']} recorded symptoms were "
                "reported. Rarer, more specific symptoms carry slightly more weight than "
                "very common ones."
            ),
        },
        {
            "label": "Coverage of your selected symptoms",
            "weight": 35,
            "value_percent": round(100 * components["input_coverage"]),
            "detail": (
                f"{len(matched)} of the {result['reported_count']} symptoms you selected can "
                "be explained by this condition."
            ),
        },
        {
            "label": "Rule support",
            "weight": 15,
            "value_percent": round(100 * components["rule_support"]),
            "detail": (
                f"Rule {rule['id']} was satisfied ({rule['strength']} strength)."
                if rule
                else "No named rule was satisfied, so only a small default support value is used."
            ),
        },
    ]
    if risk_matches:
        rows.append(
            {
                "label": "Risk-factor overlap (small bonus)",
                "weight": 0,
                "value_percent": round(100 * components["risk_bonus"] / 0.05) if components["risk_bonus"] else 0,
                "detail": (
                    "Reported risk factors linked to this condition: "
                    + list_phrase([item["name"] for item in risk_matches])
                    + ". A risk factor is not a symptom and does not establish a condition."
                ),
            }
        )
    return rows


def build_analysis_summary(
    results: list[dict[str, Any]],
    weak_matches: list[dict[str, Any]],
    reported_count: int,
    unknown_symptoms: list[str],
) -> str:
    if not reported_count:
        return (
            "No recognised symptoms were submitted. Select at least one symptom that is "
            "represented in the knowledge base."
        )
    if not results:
        base = (
            "None of the selected symptoms produced a knowledge-base match of two or more "
            "symptoms. That does not mean the symptoms are unimportant or that no condition "
            "is present; it only means the prototype's small knowledge base has no strong "
            "overlap for this combination."
        )
    else:
        top = results[0]
        base = (
            f"{len(results)} condition(s) share at least two of the selected symptoms. "
            f"The highest knowledge-base overlap is {top['condition']} at "
            f"{top['match_percent']}% ({top['match_level']}). This is not a diagnosis and not "
            "a probability."
        )
    if weak_matches:
        base += (
            f" A further {len(weak_matches)} condition(s) share a single symptom with the "
            "selection and are listed separately as weak overlaps."
        )
    if unknown_symptoms:
        base += (
            f" {len(unknown_symptoms)} entered symptom(s) are not represented in this "
            "knowledge base and were ignored."
        )
    return base
