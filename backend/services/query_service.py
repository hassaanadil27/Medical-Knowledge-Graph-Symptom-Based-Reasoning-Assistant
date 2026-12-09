"""Query, exploration and provenance services used by the REST API."""

from __future__ import annotations

import json
from typing import Any

from rdflib import Graph

from backend import config
from backend.knowledge_graph.graph_loader import MED, KnowledgeBase
from backend.reasoning.reasoning_engine import ReasoningEngine
from backend.reasoning.rules import RuleSet


class QueryService:
    """Thin service layer so API routes stay small and readable."""

    def __init__(self, knowledge_base: KnowledgeBase, ruleset: RuleSet, engine: ReasoningEngine) -> None:
        self.kb = knowledge_base
        self.rules = ruleset
        self.engine = engine
        self.demo_cases = self._load_demo_cases()

    @staticmethod
    def _load_demo_cases() -> list[dict[str, Any]]:
        path = config.DATA_DIR / "demo_cases.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    # -- metadata --------------------------------------------------------
    def meta(self) -> dict[str, Any]:
        stats = self.kb.stats()
        stats["rules"] = len(self.rules.rules)
        stats["safety_rules"] = len(self.rules.safety_rules)
        return {
            "title": config.APP_TITLE,
            "version": config.APP_VERSION,
            "stats": stats,
            "disclaimer": config.DISCLAIMER_HEADER,
            "matching_method": self.engine.matching_method(),
            "explanation_types": {
                "source_supported_fact": (
                    "A relationship stored in the knowledge graph and traceable to a public "
                    "medical source listed with the condition."
                ),
                "system_generated_reasoning": (
                    "A match produced by comparing reported symptoms with the knowledge graph "
                    "and applying a named rule. It is not a medical fact or a diagnosis."
                ),
            },
            "knowledge_graph": {
                "format": "RDF Turtle (.ttl), loaded with RDFLib",
                "file": "backend/knowledge_graph/medical_knowledge.ttl",
                "namespace": str(MED),
            },
        }

    def stats(self) -> dict[str, int]:
        stats = self.kb.stats()
        stats["rules"] = len(self.rules.rules)
        return stats

    def demo(self) -> list[dict[str, Any]]:
        return self.demo_cases

    def sources(self) -> list[dict[str, Any]]:
        return [source.as_dict() for source in sorted(self.kb.sources.values(), key=lambda s: s.publisher)]

    def rules_list(self) -> list[dict[str, Any]]:
        return self.rules.as_list()

    def safety_rules(self) -> list[dict[str, Any]]:
        return [
            {
                "id": rule.id,
                "name": rule.name,
                "level": rule.level,
                "if_all": self.kb.symptom_names(rule.if_all),
                "if_any": self.kb.symptom_names(rule.if_any),
                "message": rule.message,
                "rationale": rule.rationale,
                "sources": self.kb.source_dicts(rule.sources),
            }
            for rule in self.rules.safety_rules
        ]

    # -- entity lists ----------------------------------------------------
    def diseases(self) -> list[dict[str, Any]]:
        items = []
        for disease in sorted(self.kb.diseases.values(), key=lambda d: d.name):
            items.append(
                {
                    "id": disease.id,
                    "name": disease.name,
                    "definition": disease.definition,
                    "symptom_count": len(disease.symptom_ids),
                    "risk_factor_count": len(disease.risk_factor_ids),
                    "consultation_count": len(disease.consultation_ids),
                    "source_count": len(disease.source_ids),
                }
            )
        return items

    def symptoms(self) -> list[dict[str, Any]]:
        return [
            symptom.as_dict()
            for symptom in sorted(self.kb.symptoms.values(), key=lambda s: s.name)
        ]

    def risk_factors(self) -> list[dict[str, Any]]:
        return [
            risk.as_dict() for risk in sorted(self.kb.risk_factors.values(), key=lambda r: r.name)
        ]

    def specialists(self) -> list[dict[str, Any]]:
        return [
            specialist.as_dict()
            for specialist in sorted(self.kb.specialists.values(), key=lambda s: s.name)
        ]

    def search(self, query: str) -> list[dict[str, Any]]:
        return self.kb.search(query)

    # -- triples & graph -------------------------------------------------
    def graph(self, focus: str | None = None, depth: int = 1, view: str = "overview") -> dict[str, Any]:
        if focus:
            resolved = self.kb.resolve_entity(focus)
            focus_id = resolved[1] if resolved else None
        else:
            focus_id = None
        return self.kb.graph_elements(focus=focus_id, depth=depth, view=view)

    def triples(
        self,
        subject: str | None = None,
        predicate: str | None = None,
        obj: str | None = None,
    ) -> dict[str, Any]:
        results = self.kb.query_triples(subject=subject, predicate=predicate, obj=obj)
        objects = self._unique_entities(results, "object")
        subjects = self._unique_entities(results, "subject")
        return {
            "query": {"subject": subject, "predicate": predicate, "object": obj},
            "count": len(results),
            "triples": results,
            "distinct_objects": objects,
            "distinct_subjects": subjects,
        }

    @staticmethod
    def _unique_entities(triples: list[dict[str, Any]], side: str) -> list[dict[str, str]]:
        seen: dict[str, str] = {}
        for triple in triples:
            entity_id = triple[f"{side}_id"]
            if entity_id not in seen:
                seen[entity_id] = triple[side]
        return [{"id": key, "name": value} for key, value in sorted(seen.items(), key=lambda kv: kv[1])]

    def sparql(self, query: str, limit: int = 200) -> dict[str, Any]:
        """Run a read-only SPARQL query against the in-memory graph."""
        cleaned = query.strip()
        lowered = cleaned.lower()
        forbidden = ("insert", "delete", "drop", "clear", "load", "create", "add", "move", "copy")
        if any(f" {word} " in f" {lowered} " for word in forbidden):
            raise ValueError("Only read-only SELECT and ASK queries are allowed.")
        if not (lowered.startswith("select") or lowered.startswith("ask") or "prefix" in lowered):
            raise ValueError("Only SELECT and ASK queries are supported.")

        prefixes = (
            f"PREFIX med: <{MED}>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
            "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n"
            "PREFIX owl: <http://www.w3.org/2002/07/owl#>\n"
        )
        graph: Graph = self.kb.graph
        result = graph.query(prefixes + cleaned)

        if result.type == "ASK":
            return {"query_type": "ASK", "boolean": bool(result.askAnswer), "rows": []}

        rows = []
        for row in result:
            if len(rows) >= limit:
                break
            mapped = {}
            for key in result.vars:
                value = row[key]  # type: ignore[index]
                mapped[str(key)] = None if value is None else str(value).split("#")[-1]
            rows.append(mapped)
        return {
            "query_type": "SELECT",
            "variables": [str(v) for v in result.vars],
            "row_count": len(rows),
            "limit": limit,
            "rows": rows,
        }
