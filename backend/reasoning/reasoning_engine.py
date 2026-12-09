"""Transparent rule-based reasoning engine.

The engine works only with facts already present in the knowledge graph plus
user-selected symptoms. It produces a ranked, fully explainable list of
conditions whose recorded symptom profiles overlap with the selection.

Score (0-1), explained in the UI and the report:

    0.50 * weighted coverage of the condition's recorded symptoms
  + 0.35 * share of the user's selected symptoms explained by the condition
  + rule support (0.15 for a high-strength rule, 0.12 moderate, 0.05 low,
                  0.075 when no rule fired but 2+ symptoms overlap)
  + up to 0.05 for reported risk factors linked to the condition

The score is a knowledge-base overlap measure. It is NOT a probability of disease.
"""

from __future__ import annotations

from typing import Any, Iterable

from backend import config
from backend.knowledge_graph.graph_loader import KnowledgeBase
from backend.reasoning.rules import RuleMatch, RuleSet
from backend.services import explanation_service as explain


class ReasoningEngine:
    def __init__(self, knowledge_base: KnowledgeBase, ruleset: RuleSet | None = None) -> None:
        self.kb = knowledge_base
        self.rules = ruleset or RuleSet(knowledge_base)

    # -- public API ------------------------------------------------------
    def analyze(self, symptom_values: Iterable[str], risk_values: Iterable[str] = ()) -> dict[str, Any]:
        reported_ids, unknown_symptoms = self._resolve_symptoms(symptom_values)
        risk_ids, unknown_risk = self._resolve_risk_factors(risk_values)

        reported_ids = reported_ids[: config.MAX_SYMPTOMS_PER_REQUEST]
        risk_ids = risk_ids[: config.MAX_RISK_FACTORS_PER_REQUEST]

        best_rules = self.rules.best_match_per_target(reported_ids)
        results: list[dict[str, Any]] = []
        weak: list[dict[str, Any]] = []

        for disease in self.kb.diseases.values():
            match = self._evaluate_disease(disease.id, reported_ids, risk_ids, best_rules)
            if match is None:
                continue
            if match["match_level_key"] == "weak":
                weak.append(match)
            else:
                results.append(match)

        results.sort(key=lambda item: (item["match_score"], item["matched_count"]), reverse=True)
        weak.sort(key=lambda item: item["match_score"], reverse=True)
        weak = weak[:8]

        for rank, result in enumerate(results, start=1):
            result["rank"] = rank
        for rank, result in enumerate(weak, start=1):
            result["rank"] = rank

        safety_alerts = self.rules.evaluate_safety(reported_ids)
        emergency_symptoms = [
            symptom.as_dict()
            for symptom in self.kb.symptoms.values()
            if symptom.emergency and symptom.id in set(reported_ids)
        ]

        return {
            "results": results,
            "weak_matches": weak,
            "safety_alerts": safety_alerts,
            "emergency_symptoms": emergency_symptoms,
            "reported_symptoms": self.kb.symptom_names(reported_ids),
            "reported_risk_factors": self.kb.risk_factor_names(risk_ids),
            "unknown_symptoms": unknown_symptoms,
            "unknown_risk_factors": unknown_risk,
            "summary_text": explain.build_analysis_summary(
                results, weak, len(reported_ids), unknown_symptoms
            ),
            "match_summary": {
                "reported_symptom_count": len(reported_ids),
                "conditions_evaluated": len(self.kb.diseases),
                "conditions_matched": len(results),
                "strong": sum(1 for r in results if r["match_level_key"] == "strong"),
                "moderate": sum(1 for r in results if r["match_level_key"] == "moderate"),
                "limited": sum(1 for r in results if r["match_level_key"] == "limited"),
                "weak_single_symptom": len(weak),
                "rules_fired": len(best_rules),
            },
            "matching_method": self.matching_method(),
            "disclaimer": config.DISCLAIMER_HEADER,
        }

    def matching_method(self) -> dict[str, Any]:
        return {
            "formula": (
                "0.50 × weighted symptom-profile coverage + 0.35 × share of selected "
                "symptoms explained + rule support + small risk-factor bonus"
            ),
            "weights": {
                "symptom_profile_coverage": config.WEIGHT_KB_COVERAGE,
                "selected_symptom_coverage": config.WEIGHT_INPUT_COVERAGE,
                "rule_support": config.WEIGHT_RULE_SUPPORT,
            },
            "thresholds": {
                "strong": round(100 * config.STRONG_THRESHOLD),
                "moderate": round(100 * config.MODERATE_THRESHOLD),
                "minimum_matched_symptoms": config.MIN_SYMPTOMS_FOR_MATCH,
            },
            "labels": config.LEVEL_LABELS,
            "score_meaning": (
                "This percentage represents overlap between the entered symptoms and symptoms "
                "represented in the educational knowledge graph. It is NOT a probability that "
                "the user has the condition."
            ),
            "missing_information": (
                "Symptoms recorded for a condition but not reported are listed for information "
                "only. They were not reported, which does not mean they are absent."
            ),
            "rule_note": (
                "Rules are named IF/THEN patterns stored in data/rules.json. They add explicit "
                "support and are shown for every result; they never state a diagnosis."
            ),
        }

    # -- internals -------------------------------------------------------
    def _resolve_symptoms(self, values: Iterable[str]) -> tuple[list[str], list[str]]:
        resolved: list[str] = []
        unknown: list[str] = []
        for value in values:
            if not isinstance(value, str) or not value.strip():
                continue
            symptom_id = self.kb.resolve_symptom(value)
            if symptom_id is None:
                label = value.strip()[:80]
                if label not in unknown:
                    unknown.append(label)
                continue
            if symptom_id not in resolved:
                resolved.append(symptom_id)
        return resolved, unknown

    def _resolve_risk_factors(self, values: Iterable[str]) -> tuple[list[str], list[str]]:
        resolved: list[str] = []
        unknown: list[str] = []
        for value in values:
            if not isinstance(value, str) or not value.strip():
                continue
            key = value.strip().lower().replace("_", " ").replace("-", " ")
            match = next(
                (
                    risk.id
                    for risk in self.kb.risk_factors.values()
                    if key in {risk.id, risk.name.lower()}
                ),
                None,
            )
            if match is None:
                unknown.append(value.strip()[:80])
            elif match not in resolved:
                resolved.append(match)
        return resolved, unknown

    def _evaluate_disease(
        self,
        disease_id: str,
        reported_ids: list[str],
        risk_ids: list[str],
        best_rules: dict[str, RuleMatch],
    ) -> dict[str, Any] | None:
        disease = self.kb.diseases[disease_id]
        reported_set = set(reported_ids)
        matched_ids = [sid for sid in disease.symptom_ids if sid in reported_set]
        if not matched_ids:
            return None

        symptoms = [self.kb.symptoms[sid] for sid in disease.symptom_ids]
        total_weight = sum(symptom.weight for symptom in symptoms) or 1.0
        matched_weight = sum(self.kb.symptoms[sid].weight for sid in matched_ids)
        kb_coverage = matched_weight / total_weight
        input_coverage = len(matched_ids) / max(1, len(reported_ids))

        rule_match = best_rules.get(disease_id)
        if rule_match is not None:
            rule_support = rule_match.rule.bonus
        elif len(matched_ids) >= 2:
            rule_support = 0.075
        else:
            rule_support = 0.03

        matched_risk_ids = [rid for rid in disease.risk_factor_ids if rid in set(risk_ids)]
        risk_bonus = min(0.05, 0.025 * len(matched_risk_ids))

        score = (
            config.WEIGHT_KB_COVERAGE * kb_coverage
            + config.WEIGHT_INPUT_COVERAGE * input_coverage
            + rule_support
            + risk_bonus
        )
        score = round(min(0.99, max(0.0, score)), 4)

        level_key = self._match_level(score, len(matched_ids), rule_match is not None)

        rule_output = self._rule_output(rule_match) if rule_match else None
        matched_names = [self.kb.symptoms[sid].name for sid in matched_ids]
        unreported = [
            {"id": sid, "name": self.kb.symptoms[sid].name}
            for sid in disease.symptom_ids
            if sid not in reported_set
        ]
        matched_risk = self.kb.risk_factor_names(matched_risk_ids)

        supporting_facts = [
            self.kb._triple(disease_id, "hasSymptom", sid) for sid in matched_ids
        ]
        supporting_facts += [
            self.kb._triple(rid, "increasesRiskOf", disease_id) for rid in matched_risk_ids
        ]

        result = {
            "condition": disease.name,
            "condition_id": disease.id,
            "match_level": config.LEVEL_LABELS[level_key],
            "match_level_key": level_key,
            "match_score": score,
            "match_percent": round(100 * score),
            "matched_symptoms": self.kb.symptom_names(matched_ids),
            "unreported_symptoms": unreported,
            "matched_count": len(matched_ids),
            "known_symptom_count": len(disease.symptom_ids),
            "reported_count": len(reported_ids),
            "risk_factors": [
                {
                    **item,
                    "reported": item["id"] in set(risk_ids),
                }
                for item in self.kb.risk_factor_names(disease.risk_factor_ids)
            ],
            "matched_risk_factors": matched_risk,
            "consultations": self.kb.consultation_names(disease.consultation_ids),
            "rule": rule_output,
            "supporting_facts": supporting_facts,
            "sources": self.kb.source_dicts(disease.source_ids),
            "note": disease.note,
            "when_to_seek_care": disease.when_to_seek_care,
            "definition": disease.definition,
            "score_components": {
                "kb_coverage": round(kb_coverage, 4),
                "input_coverage": round(input_coverage, 4),
                "rule_support": round(rule_support, 4),
                "risk_bonus": round(risk_bonus, 4),
            },
            "why": explain.build_why(
                disease.name,
                matched_names,
                len(disease.symptom_ids),
                len(reported_ids),
                rule_output,
                [item["name"] for item in matched_risk],
            ),
        }
        result["explanation"] = explain.build_result_explanation(
            disease.name,
            matched_names,
            rule_output,
            result["match_level"],
            result["match_percent"],
        )
        result["score_breakdown"] = explain.format_score_breakdown(result)
        return result

    @staticmethod
    def _match_level(score: float, matched_count: int, rule_fired: bool) -> str:
        if matched_count >= config.MIN_SYMPTOMS_FOR_MATCH and score >= config.STRONG_THRESHOLD:
            return "strong"
        if matched_count >= config.MIN_SYMPTOMS_FOR_MATCH and score >= config.MODERATE_THRESHOLD:
            return "moderate"
        if matched_count >= config.MIN_SYMPTOMS_FOR_MATCH or rule_fired:
            return "limited"
        return "weak"

    def _rule_output(self, match: RuleMatch) -> dict[str, Any]:
        output = self.rules.as_dict(match.rule)
        output.update(
            {
                "matched_conditions": self.kb.symptom_names(match.matched),
                "missing_conditions": self.kb.symptom_names(match.missing),
                "status": "satisfied",
                "min_conditions": match.rule.min_conditions,
                "condition_count": len(match.rule.conditions),
            }
        )
        return output
