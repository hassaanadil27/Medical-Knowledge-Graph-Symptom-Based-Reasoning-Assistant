"""Deterministic natural-language question parser.

This is intentionally NOT a large language model. It uses keyword rules and
entity matching against the knowledge graph, so the medical knowledge base and
the rules remain the only source of answers. Every parsed question is shown to
the user together with the structured interpretation, which keeps the step
transparent and reproducible.
"""

from __future__ import annotations

import re
from typing import Any

from backend import config
from backend.knowledge_graph.graph_loader import KnowledgeBase, normalise
from backend.reasoning.reasoning_engine import ReasoningEngine
from backend.services.query_service import QueryService

DISEASE_ALIASES: dict[str, str] = {
    "flu": "influenza",
    "covid": "covid-19",
    "covid 19": "covid-19",
    "coronavirus": "covid-19",
    "stomach flu": "gastroenteritis",
    "stomach bug": "gastroenteritis",
    "hay fever": "allergic-rhinitis",
    "uti": "uti",
    "urinary tract infection": "uti",
    "urinary tract infections": "uti",
    "high blood pressure": "hypertension",
    "anemia": "iron-deficiency-anemia",
    "anaemia": "iron-deficiency-anemia",
    "iron deficiency": "iron-deficiency-anemia",
    "acid reflux": "gerd",
    "reflux": "gerd",
    "gord": "gerd",
    "sinus infection": "sinusitis",
    "chest infection": "pneumonia",
    "sugar disease": "diabetes",
}

INTENT_LABELS = {
    "symptoms_of_disease": "Symptoms associated with a condition",
    "risk_factors_of_disease": "Risk factors for a condition",
    "consultation_for_disease": "Usual consultation route",
    "sources_for_disease": "Sources supporting a condition",
    "diseases_with_symptoms": "Conditions sharing the reported symptoms",
    "analysis": "Symptom analysis",
    "entity_info": "Entity information",
    "entity_search": "Entity search",
    "no_match": "No knowledge-base match",
}

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did", "what",
    "which", "who", "whom", "whose", "when", "where", "why", "how", "of", "for",
    "with", "and", "or", "to", "in", "on", "at", "by", "from", "about", "tell",
    "me", "i", "my", "we", "our", "you", "your", "it", "its", "that", "this",
    "these", "those", "can", "could", "should", "would", "may", "might", "have",
    "has", "had", "be", "been", "being", "associated", "related", "linked",
    "conditions", "condition", "diseases", "disease", "symptoms", "symptom",
    "cause", "causes", "caused", "usually", "common", "commonly", "evaluates",
    "evaluate", "consult", "consultation", "doctor", "specialist", "there", "any",
}


class NLPService:
    def __init__(
        self,
        knowledge_base: KnowledgeBase,
        engine: ReasoningEngine,
        query_service: QueryService,
    ) -> None:
        self.kb = knowledge_base
        self.engine = engine
        self.queries = query_service
        self.disease_phrases = self._build_disease_phrases()

    def _build_disease_phrases(self) -> dict[str, str]:
        phrases: dict[str, str] = {}
        for alias, disease_id in DISEASE_ALIASES.items():
            if disease_id in self.kb.diseases:
                phrases[normalise(alias)] = disease_id
        for disease in self.kb.diseases.values():
            phrases[normalise(disease.name)] = disease.id
            phrases[normalise(disease.id)] = disease.id
        # Longest phrases are matched first, so "hay fever" is not read as "fever".
        return dict(sorted(phrases.items(), key=lambda item: len(item[0]), reverse=True))

    # -- extraction ------------------------------------------------------
    @staticmethod
    def _remove_matches(text: str, phrases: dict[str, str]) -> tuple[list[str], str]:
        found: list[str] = []
        remaining = f" {text} "
        for phrase, entity_id in phrases.items():
            pattern = r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])"
            if re.search(pattern, remaining):
                if entity_id not in found:
                    found.append(entity_id)
                remaining = re.sub(pattern, " ", remaining)
        return found, normalise(remaining)

    def parse(self, question: str) -> dict[str, Any]:
        text = normalise(question[: config.MAX_TEXT_LENGTH])
        disease_ids, remaining = self._remove_matches(text, self.disease_phrases)
        symptom_ids, remaining = self._remove_matches(remaining, self.kb.alias_index)
        risk_ids, remaining = self._remove_matches(
            remaining,
            {normalise(r.name): r.id for r in self.kb.risk_factors.values()}
            | {normalise(r.id): r.id for r in self.kb.risk_factors.values()},
        )
        intent = self._detect_intent(text, disease_ids, symptom_ids, risk_ids)
        leftover = " ".join(
            word for word in remaining.split() if word not in STOPWORDS and len(word) > 2
        )
        return {
            "intent": intent,
            "intent_label": INTENT_LABELS.get(intent, intent),
            "disease_ids": disease_ids,
            "symptom_ids": symptom_ids,
            "risk_factor_ids": risk_ids,
            "remaining_text": leftover,
            "method": (
                "Deterministic keyword rules and entity matching against the knowledge graph. "
                "No language model is used, so the same question always produces the same "
                "interpretation."
            ),
        }

    @staticmethod
    def _detect_intent(
        text: str,
        disease_ids: list[str],
        symptom_ids: list[str],
        risk_ids: list[str],
    ) -> str:
        if re.search(r"\b(risk factor|risk factors|who is at risk|risk of)\b", text):
            return "risk_factors_of_disease" if disease_ids else "entity_info"
        if re.search(r"\b(source|sources|reference|references|provenance|where did)\b", text):
            return "sources_for_disease" if disease_ids else "entity_search"
        if re.search(r"\b(which|what) (doctor|specialist|consultation)\b", text) or re.search(
            r"\b(who should|who usually|which specialist|need to see|see a doctor)\b", text
        ):
            return "consultation_for_disease" if disease_ids else "entity_search"
        if re.search(r"\bsymptoms?\b", text) and disease_ids:
            return "symptoms_of_disease"
        if re.search(
            r"\b(which|what) (conditions?|diseases?)\b|\bassociated with\b|\brelated to\b|"
            r"\bcould cause\b|\bmay cause\b|\bwhat could\b|\bmatches?\b|\bshare\b",
            text,
        ):
            return "diseases_with_symptoms" if symptom_ids or risk_ids else "entity_search"
        if re.search(r"\b(what is|what are|tell me about|explain|define|describe)\b", text):
            if disease_ids or symptom_ids or risk_ids:
                return "entity_info"
        if symptom_ids:
            return "analysis"
        if disease_ids:
            return "entity_info"
        return "entity_search"

    # -- answering -------------------------------------------------------
    def ask(self, question: str) -> dict[str, Any]:
        parsed = self.parse(question)
        disease = self.kb.diseases.get(parsed["disease_ids"][0]) if parsed["disease_ids"] else None
        symptoms = self.kb.symptom_names(parsed["symptom_ids"])
        intent = parsed["intent"]

        answer: dict[str, Any]
        if intent == "symptoms_of_disease" and disease:
            answer = self._symptoms_answer(disease.id)
        elif intent == "risk_factors_of_disease" and disease:
            answer = self._risk_factor_answer(disease.id)
        elif intent == "consultation_for_disease" and disease:
            answer = self._consultation_answer(disease.id)
        elif intent == "sources_for_disease" and disease:
            answer = self._sources_answer(disease.id)
        elif intent == "diseases_with_symptoms" and (symptoms or parsed["risk_factor_ids"]):
            answer = self._analysis_answer(parsed["symptom_ids"], parsed["risk_factor_ids"])
        elif intent in {"analysis", "diseases_with_symptoms"} and symptoms:
            answer = self._analysis_answer(parsed["symptom_ids"], parsed["risk_factor_ids"])
        elif intent == "entity_info" and (disease or symptoms or parsed["risk_factor_ids"]):
            entity_id = (
                disease.id
                if disease
                else parsed["symptom_ids"][0]
                if parsed["symptom_ids"]
                else parsed["risk_factor_ids"][0]
            )
            answer = self._entity_answer(entity_id)
        elif intent == "entity_search":
            answer = self._search_answer(question)
        else:
            answer = {
                "type": "text",
                "headline": "The question could not be mapped to the knowledge base",
                "text": (
                    "This prototype understands a limited set of question patterns about "
                    "conditions, symptoms, risk factors, consultations and sources. Try one of "
                    "the suggested questions below."
                ),
                "items": [],
                "triples": [],
            }

        return {
            "question": question,
            "interpretation": {
                **parsed,
                "disease": {"id": disease.id, "name": disease.name} if disease else None,
                "symptoms": symptoms,
                "risk_factors": self.kb.risk_factor_names(parsed["risk_factor_ids"]),
            },
            "answer": answer,
            "disclaimer": config.DISCLAIMER_HEADER,
            "suggested_questions": [
                "Which conditions are associated with fever and cough?",
                "What symptoms are associated with influenza?",
                "Who usually evaluates asthma?",
                "What are the risk factors for dengue?",
                "Tell me about migraine",
                "What is the source for diabetes?",
            ],
        }

    def _symptoms_answer(self, disease_id: str) -> dict[str, Any]:
        detail = self.kb.disease_detail(disease_id) or {}
        triples = self.kb.triples_for_disease(disease_id, include_sources=False)
        symptom_triples = [t for t in triples if t["predicate"] == "hasSymptom"]
        names = [item["name"] for item in detail.get("symptoms", [])]
        return {
            "type": "triples",
            "headline": f"{detail.get('name')} — symptoms recorded in the knowledge base",
            "text": (
                f"The knowledge base records {len(names)} symptom(s) for {detail.get('name')}: "
                + ", ".join(names)
                + ". This is a source-supported list, not a statement about any individual."
            ),
            "items": [],
            "triples": symptom_triples,
            "entity": detail,
            "detail_note": detail.get("note", ""),
        }

    def _risk_factor_answer(self, disease_id: str) -> dict[str, Any]:
        detail = self.kb.disease_detail(disease_id) or {}
        triples = [t for t in self.kb.triples_for_disease(disease_id, False) if t["predicate"] == "hasRiskFactor"]
        names = [item["name"] for item in detail.get("risk_factors", [])]
        return {
            "type": "triples",
            "headline": f"{detail.get('name')} — risk factors recorded in the knowledge base",
            "text": (
                "Risk factors are things associated with a higher chance of a condition in "
                "populations. They are not symptoms and they do not establish that a person "
                "has the condition. Recorded factors: "
                + (", ".join(names) if names else "none in this knowledge base")
                + "."
            ),
            "items": [],
            "triples": triples,
            "entity": detail,
        }

    def _consultation_answer(self, disease_id: str) -> dict[str, Any]:
        detail = self.kb.disease_detail(disease_id) or {}
        triples = [
            t
            for t in self.kb.triples_for_disease(disease_id, False)
            if t["predicate"] == "recommendedConsultation"
        ]
        names = [item["name"] for item in detail.get("consultations", [])]
        return {
            "type": "triples",
            "headline": f"{detail.get('name')} — usual consultation route",
            "text": (
                "For educational purposes, this condition is commonly evaluated by: "
                + (", ".join(names) if names else "a general practitioner")
                + ". This is general information about usual care routes, not a "
                "recommendation that any particular person needs a particular specialist."
            ),
            "items": [],
            "triples": triples,
            "entity": detail,
        }

    def _sources_answer(self, disease_id: str) -> dict[str, Any]:
        detail = self.kb.disease_detail(disease_id) or {}
        return {
            "type": "sources",
            "headline": f"{detail.get('name')} — public medical sources",
            "text": (
                "The relationships stored for this condition are based on the following public "
                "medical sources. The knowledge graph records them as hasSource triples."
            ),
            "items": detail.get("sources", []),
            "triples": [
                t
                for t in self.kb.triples_for_disease(disease_id)
                if t["predicate"] == "hasSource"
            ],
            "entity": detail,
        }

    def _analysis_answer(self, symptom_ids: list[str], risk_ids: list[str]) -> dict[str, Any]:
        analysis = self.engine.analyze(symptom_ids, risk_ids)
        compact = [
            {
                "condition": item["condition"],
                "condition_id": item["condition_id"],
                "match_level": item["match_level"],
                "match_level_key": item["match_level_key"],
                "match_percent": item["match_percent"],
                "matched_symptoms": item["matched_symptoms"],
                "rule": item["rule"]["id"] if item["rule"] else None,
            }
            for item in analysis["results"]
        ]
        text = (
            f"Comparing {len(symptom_ids)} reported symptom(s) with the knowledge graph produced "
            f"{len(compact)} condition(s) sharing at least two symptoms. "
            + (
                f"The highest overlap is {compact[0]['condition']} at {compact[0]['match_percent']}%."
                if compact
                else "No condition shares two or more of the reported symptoms."
            )
            + " This is a knowledge-base overlap, not a diagnosis."
        )
        return {
            "type": "analysis",
            "headline": "Conditions sharing the reported symptoms",
            "text": text,
            "items": [],
            "triples": [],
            "results": compact,
            "weak_matches": [
                {"condition": item["condition"], "match_percent": item["match_percent"]}
                for item in analysis["weak_matches"]
            ],
            "safety_alerts": analysis["safety_alerts"],
            "unknown_symptoms": analysis["unknown_symptoms"],
            "parsed_symptoms": analysis["reported_symptoms"],
        }

    def _entity_answer(self, entity_id: str) -> dict[str, Any]:
        detail = self.kb.entity_detail(entity_id)
        if detail is None:
            return self._search_answer(entity_id)
        entity_type = detail.get("type")
        headline = f"{detail.get('name')} — {entity_type}"
        if entity_type == "disease":
            text = (
                f"{detail.get('definition')} This condition has "
                f"{len(detail.get('symptoms', []))} symptoms, "
                f"{len(detail.get('risk_factors', []))} risk factors and is commonly evaluated by "
                f"{', '.join(item['name'] for item in detail.get('consultations', []))}."
            )
        elif entity_type == "symptom":
            text = (
                f"{detail.get('definition')} In this knowledge base it is linked to "
                f"{len(detail.get('diseases', []))} condition(s)."
            )
        elif entity_type == "riskFactor":
            text = (
                f"{detail.get('definition')} It is associated with "
                f"{len(detail.get('diseases', []))} condition(s) in this knowledge base."
            )
        else:
            text = detail.get("definition", "")
        return {
            "type": "entity",
            "headline": headline,
            "text": text,
            "items": [],
            "triples": detail.get("triples", []),
            "entity": detail,
        }

    def _search_answer(self, question: str) -> dict[str, Any]:
        matches = self.kb.search(question, limit=10)
        if not matches:
            return {
                "type": "text",
                "headline": "No matching entity found",
                "text": (
                    "No condition, symptom, risk factor or specialist in this knowledge base "
                    "matches that question. This symptom may not currently be represented in "
                    "the knowledge base."
                ),
                "items": [],
                "triples": [],
            }
        return {
            "type": "search",
            "headline": f"{len(matches)} matching knowledge-base entries",
            "text": "Select an entry to explore its relationships, or rephrase the question.",
            "items": matches,
            "triples": [],
        }
