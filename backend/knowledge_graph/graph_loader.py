"""Load the Turtle knowledge graph with RDFLib and expose typed, queryable views.

The RDF graph is the single runtime source of medical truth for the application.
Nothing in this module adds medical facts: it only reads the triples that were
generated from the sourced data files.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Iterable

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS

from backend import config

MED = Namespace("https://medkg.group3.edu/ontology#")

# Predicates that connect medical entities, in display order.
RELATIONSHIP_PREDICATES: dict[str, URIRef] = {
    "hasSymptom": MED.hasSymptom,
    "mayIndicate": MED.mayIndicate,
    "hasRiskFactor": MED.hasRiskFactor,
    "increasesRiskOf": MED.increasesRiskOf,
    "recommendedConsultation": MED.recommendedConsultation,
    "commonlyEvaluates": MED.commonlyEvaluates,
    "hasSource": MED.hasSource,
}

PREDICATE_NAMES: dict[URIRef, str] = {uri: name for name, uri in RELATIONSHIP_PREDICATES.items()}

ENTITY_CLASSES = {
    MED.Disease: "disease",
    MED.Symptom: "symptom",
    MED.RiskFactor: "riskFactor",
    MED.Specialist: "specialist",
    MED.Source: "source",
}


class KnowledgeBaseError(RuntimeError):
    """Raised when the knowledge graph cannot be loaded or is inconsistent."""


@dataclass
class Symptom:
    id: str
    name: str
    definition: str
    weight: float
    aliases: list[str] = field(default_factory=list)
    emergency: bool = False
    disease_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "definition": self.definition,
            "weight": self.weight,
            "aliases": self.aliases,
            "emergency": self.emergency,
            "disease_count": len(self.disease_ids),
        }


@dataclass
class Disease:
    id: str
    name: str
    definition: str
    note: str
    when_to_seek_care: str
    symptom_ids: list[str] = field(default_factory=list)
    risk_factor_ids: list[str] = field(default_factory=list)
    consultation_ids: list[str] = field(default_factory=list)
    source_ids: list[str] = field(default_factory=list)


@dataclass
class RiskFactor:
    id: str
    name: str
    definition: str
    disease_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "definition": self.definition,
            "disease_count": len(self.disease_ids),
        }


@dataclass
class Specialist:
    id: str
    name: str
    definition: str
    note: str
    disease_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "definition": self.definition,
            "note": self.note,
            "disease_count": len(self.disease_ids),
        }


@dataclass
class Source:
    id: str
    name: str
    publisher: str
    url: str
    accessed: str
    supports: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "publisher": self.publisher,
            "url": self.url,
            "accessed": self.accessed,
            "supports": self.supports,
        }


def normalise(text: str) -> str:
    """Make user text comparable: lowercase, no punctuation, single spaces."""
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("_", " ").replace("-", " ")
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


class KnowledgeBase:
    """Typed access layer over the RDFLib graph."""

    def __init__(self, kg_file=None) -> None:
        self.path = kg_file or config.KG_FILE
        self.graph = Graph()
        self.diseases: dict[str, Disease] = {}
        self.symptoms: dict[str, Symptom] = {}
        self.risk_factors: dict[str, RiskFactor] = {}
        self.specialists: dict[str, Specialist] = {}
        self.sources: dict[str, Source] = {}
        self.alias_index: dict[str, str] = {}
        self._load()

    # -- loading ---------------------------------------------------------
    def _load(self) -> None:
        if not self.path.exists():
            raise KnowledgeBaseError(
                "Knowledge graph file not found. Run: python scripts/build_kg.py"
            )
        try:
            self.graph.parse(self.path, format="turtle")
        except Exception as error:  # rdflib raises several parser exceptions
            raise KnowledgeBaseError(f"Knowledge graph could not be parsed: {error}") from error

        if len(self.graph) == 0:
            raise KnowledgeBaseError("Knowledge graph is empty")

        for subject in self.graph.subjects(RDF.type, MED.Source):
            source = Source(
                id=self._local(subject),
                name=self._literal(subject, MED.name) or self._literal(subject, RDFS.label),
                publisher=self._literal(subject, MED.publisher),
                url=self._literal(subject, MED.url),
                accessed=self._literal(subject, MED.accessed),
                supports=self._literal(subject, MED.supports),
            )
            self.sources[source.id] = source

        for subject in self.graph.subjects(RDF.type, MED.Symptom):
            symptom_id = self._local(subject)
            symptom = Symptom(
                id=symptom_id,
                name=self._literal(subject, RDFS.label) or symptom_id,
                definition=self._literal(subject, MED.definition),
                weight=self._number(subject, MED.symptomWeight, 1.0),
                aliases=[str(alias) for alias in self.graph.objects(subject, MED.alias)],
                emergency=bool(self.graph.value(subject, MED.isEmergencyWarning)),
                disease_ids=sorted(self._targets(subject, MED.mayIndicate)),
            )
            self.symptoms[symptom_id] = symptom

        for subject in self.graph.subjects(RDF.type, MED.RiskFactor):
            risk_id = self._local(subject)
            self.risk_factors[risk_id] = RiskFactor(
                id=risk_id,
                name=self._literal(subject, RDFS.label) or risk_id,
                definition=self._literal(subject, MED.definition),
                disease_ids=sorted(self._targets(subject, MED.increasesRiskOf)),
            )

        for subject in self.graph.subjects(RDF.type, MED.Specialist):
            specialist_id = self._local(subject)
            self.specialists[specialist_id] = Specialist(
                id=specialist_id,
                name=self._literal(subject, RDFS.label) or specialist_id,
                definition=self._literal(subject, MED.definition),
                note=self._literal(subject, MED.note),
                disease_ids=sorted(self._targets(subject, MED.commonlyEvaluates)),
            )

        for subject in self.graph.subjects(RDF.type, MED.Disease):
            disease_id = self._local(subject)
            self.diseases[disease_id] = Disease(
                id=disease_id,
                name=self._literal(subject, RDFS.label) or disease_id,
                definition=self._literal(subject, MED.definition),
                note=self._literal(subject, MED.note),
                when_to_seek_care=self._literal(subject, MED.whenToSeekCare),
                symptom_ids=sorted(
                    self._targets(subject, MED.hasSymptom),
                    key=lambda sid: (-self.symptoms[sid].weight, self.symptoms[sid].name)
                    if sid in self.symptoms
                    else (0, sid),
                ),
                risk_factor_ids=sorted(self._targets(subject, MED.hasRiskFactor)),
                consultation_ids=sorted(self._targets(subject, MED.recommendedConsultation)),
                source_ids=sorted(self._targets(subject, MED.hasSource)),
            )

        self._validate_minimum_content()
        self._build_alias_index()

    def _validate_minimum_content(self) -> None:
        if not self.diseases:
            raise KnowledgeBaseError("Knowledge graph contains no diseases")
        if not self.symptoms:
            raise KnowledgeBaseError("Knowledge graph contains no symptoms")
        for disease in self.diseases.values():
            if not disease.symptom_ids:
                raise KnowledgeBaseError(f"Disease '{disease.id}' has no symptoms")
            if not disease.source_ids:
                raise KnowledgeBaseError(f"Disease '{disease.id}' has no sources")
            unknown = [sid for sid in disease.symptom_ids if sid not in self.symptoms]
            if unknown:
                raise KnowledgeBaseError(
                    f"Disease '{disease.id}' links to unknown symptoms: {', '.join(unknown)}"
                )

    def _build_alias_index(self) -> None:
        index: dict[str, str] = {}
        for symptom in self.symptoms.values():
            for value in [symptom.id, symptom.name, *symptom.aliases]:
                key = normalise(value)
                if key and key not in index:
                    index[key] = symptom.id
        self.alias_index = index

    # -- RDF helpers -----------------------------------------------------
    @staticmethod
    def _local(uri: URIRef) -> str:
        return str(uri).split("#")[-1]

    def _literal(self, subject: URIRef, predicate: URIRef) -> str:
        value = self.graph.value(subject, predicate)
        return str(value) if value is not None else ""

    def _number(self, subject: URIRef, predicate: URIRef, default: float) -> float:
        value = self.graph.value(subject, predicate)
        try:
            return float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return default

    def _targets(self, subject: URIRef, predicate: URIRef) -> list[str]:
        """Local names of objects, excluding the placeholder ontology node."""
        result = []
        for obj in self.graph.objects(subject, predicate):
            if not isinstance(obj, URIRef):
                continue
            local = self._local(obj)
            if local in {"KnowledgeBase", "Ontology"}:
                continue
            result.append(local)
        return result

    def uri(self, entity_id: str) -> URIRef:
        return URIRef(f"{MED}{entity_id}")

    # -- lookups ---------------------------------------------------------
    def resolve_symptom(self, value: str) -> str | None:
        """Resolve an id, name or alias to a canonical symptom id."""
        if not value:
            return None
        key = normalise(value)
        if key in self.symptoms:
            return key
        return self.alias_index.get(key)

    def resolve_entity(self, value: str) -> tuple[str, str] | None:
        """Resolve any entity by id, label or alias. Returns (type, id)."""
        if not value:
            return None
        key = normalise(value)
        for collection, kind in (
            (self.diseases, "disease"),
            (self.symptoms, "symptom"),
            (self.risk_factors, "riskFactor"),
            (self.specialists, "specialist"),
            (self.sources, "source"),
        ):
            if key in collection:
                return kind, key
            for entity in collection.values():  # type: ignore[union-attr]
                if normalise(entity.name) == key:
                    return kind, entity.id
        alias = self.alias_index.get(key)
        if alias:
            return "symptom", alias
        return None

    def entity_name(self, entity_id: str) -> str:
        for collection in (
            self.diseases,
            self.symptoms,
            self.risk_factors,
            self.specialists,
            self.sources,
        ):
            entity = collection.get(entity_id)
            if entity is not None:
                return entity.name
        return entity_id

    def entity_type(self, entity_id: str) -> str | None:
        if entity_id in self.diseases:
            return "disease"
        if entity_id in self.symptoms:
            return "symptom"
        if entity_id in self.risk_factors:
            return "riskFactor"
        if entity_id in self.specialists:
            return "specialist"
        if entity_id in self.sources:
            return "source"
        return None

    def symptom_names(self, ids: Iterable[str]) -> list[dict[str, str]]:
        return [
            {"id": sid, "name": self.symptoms[sid].name}
            for sid in ids
            if sid in self.symptoms
        ]

    def risk_factor_names(self, ids: Iterable[str]) -> list[dict[str, str]]:
        return [
            {"id": rid, "name": self.risk_factors[rid].name}
            for rid in ids
            if rid in self.risk_factors
        ]

    def consultation_names(self, ids: Iterable[str]) -> list[dict[str, str]]:
        return [
            {"id": cid, "name": self.specialists[cid].name, "note": self.specialists[cid].note}
            for cid in ids
            if cid in self.specialists
        ]

    def source_dicts(self, ids: Iterable[str]) -> list[dict[str, Any]]:
        return [self.sources[sid].as_dict() for sid in ids if sid in self.sources]

    # -- triples ---------------------------------------------------------
    def triples_for_disease(self, disease_id: str, include_sources: bool = True) -> list[dict[str, Any]]:
        disease = self.diseases.get(disease_id)
        if not disease:
            return []
        triples: list[dict[str, Any]] = []
        for symptom_id in disease.symptom_ids:
            triples.append(self._triple(disease_id, "hasSymptom", symptom_id))
        for risk_id in disease.risk_factor_ids:
            triples.append(self._triple(disease_id, "hasRiskFactor", risk_id))
        for specialist_id in disease.consultation_ids:
            triples.append(self._triple(disease_id, "recommendedConsultation", specialist_id))
        if include_sources:
            for source_id in disease.source_ids:
                triples.append(self._triple(disease_id, "hasSource", source_id))
        return triples

    def _triple(self, subject_id: str, predicate: str, object_id: str) -> dict[str, Any]:
        return {
            "subject": self.entity_name(subject_id),
            "subject_id": subject_id,
            "predicate": predicate,
            "object": self.entity_name(object_id),
            "object_id": object_id,
            "object_type": self.entity_type(object_id) or "unknown",
        }

    def all_triples(self) -> list[dict[str, Any]]:
        triples = []
        for subject, predicate, obj in self.graph:
            name = PREDICATE_NAMES.get(predicate)  # type: ignore[arg-type]
            if not name or not isinstance(obj, URIRef):
                continue
            subject_id, object_id = self._local(subject), self._local(obj)
            if object_id in {"KnowledgeBase", "Ontology"}:
                continue
            triples.append(self._triple(subject_id, name, object_id))
        return triples

    def query_triples(
        self,
        subject: str | None = None,
        predicate: str | None = None,
        obj: str | None = None,
    ) -> list[dict[str, Any]]:
        """Simple triple-pattern query with wildcards and name resolution."""
        subject_id = None
        if subject and normalise(subject) not in {"", "?", "any", "*"}:
            resolved = self.resolve_entity(subject)
            subject_id = resolved[1] if resolved else None
            if resolved is None:
                return []

        object_id = None
        if obj and normalise(obj) not in {"", "?", "any", "*"}:
            resolved = self.resolve_entity(obj)
            object_id = resolved[1] if resolved else None
            if resolved is None:
                return []

        predicate_name = None
        if predicate and normalise(predicate) not in {"", "?", "any", "*"}:
            key = normalise(predicate)
            for name in RELATIONSHIP_PREDICATES:
                if normalise(name) == key or normalise(name) == key.replace(" ", ""):
                    predicate_name = name
                    break
            if predicate_name is None:
                return []

        results = []
        for triple in self.all_triples():
            if subject_id and triple["subject_id"] != subject_id:
                continue
            if object_id and triple["object_id"] != object_id:
                continue
            if predicate_name and triple["predicate"] != predicate_name:
                continue
            results.append(triple)
        return results

    # -- graph visualisation ---------------------------------------------
    def graph_elements(
        self,
        focus: str | None = None,
        depth: int = 1,
        view: str = "overview",
    ) -> dict[str, Any]:
        """Return nodes and edges in a Cytoscape-friendly shape.

        ``view="overview"`` returns the disease-symptom bipartite graph, which is
        readable on first load. ``view="full"`` adds risk factors and specialists.
        ``focus`` returns a small neighbourhood around one entity.
        """
        node_ids: set[str] = set()
        predicates = {"hasSymptom"}

        if view == "full":
            node_ids.update(self.diseases)
            node_ids.update(self.symptoms)
            node_ids.update(self.risk_factors)
            node_ids.update(self.specialists)
            predicates = {name for name in RELATIONSHIP_PREDICATES if name != "hasSource"}
        elif focus:
            node_ids = self._neighbourhood(focus, depth)
            node_ids.add(focus)
            predicates = {name for name in RELATIONSHIP_PREDICATES if name != "hasSource"}
        else:
            node_ids.update(self.diseases)
            node_ids.update(self.symptoms)

        edges: list[dict[str, Any]] = []
        for subject_id, predicate, object_id in self._relationship_triples():
            if predicate not in predicates:
                continue
            if subject_id in node_ids and object_id in node_ids:
                edges.append(
                    {
                        "data": {
                            "id": f"{subject_id}__{predicate}__{object_id}",
                            "source": subject_id,
                            "target": object_id,
                            "label": predicate,
                            "predicate": predicate,
                        }
                    }
                )

        nodes = []
        for node_id in sorted(node_ids):
            node_type = self.entity_type(node_id)
            if node_type is None or node_type == "source":
                # Provenance is shown in the panel and Sources page rather than as
                # isolated nodes with no visible relationship edges.
                continue
            classes = node_type + (" focus" if node_id == focus else "")
            nodes.append(
                {
                    "data": {
                        "id": node_id,
                        "label": self.entity_name(node_id),
                        "type": node_type,
                        "focus": node_id == focus,
                    },
                    "classes": classes,
                }
            )
        return {"nodes": nodes, "edges": edges, "focus": focus, "view": view}

    def _relationship_triples(self) -> list[tuple[str, str, str]]:
        result = []
        for subject, predicate, obj in self.graph:
            name = PREDICATE_NAMES.get(predicate)  # type: ignore[arg-type]
            if not name or not isinstance(obj, URIRef):
                continue
            subject_id, object_id = self._local(subject), self._local(obj)
            if object_id in {"KnowledgeBase", "Ontology"}:
                continue
            if self.entity_type(subject_id) is None or self.entity_type(object_id) is None:
                continue
            result.append((subject_id, name, object_id))
        return result

    def _neighbourhood(self, entity_id: str, depth: int = 1) -> set[str]:
        depth = max(0, min(depth, 2))
        frontier = {entity_id}
        visited = {entity_id}
        for _ in range(depth):
            next_frontier: set[str] = set()
            for subject_id, _, object_id in self._relationship_triples():
                if subject_id in frontier:
                    next_frontier.add(object_id)
                if object_id in frontier:
                    next_frontier.add(subject_id)
            visited |= next_frontier
            frontier = next_frontier
        return visited

    # -- detail views ----------------------------------------------------
    def disease_detail(self, disease_id: str) -> dict[str, Any] | None:
        disease = self.diseases.get(disease_id)
        if disease is None:
            return None
        return {
            "id": disease.id,
            "name": disease.name,
            "type": "disease",
            "definition": disease.definition,
            "note": disease.note,
            "when_to_seek_care": disease.when_to_seek_care,
            "symptoms": self.symptom_names(disease.symptom_ids),
            "risk_factors": self.risk_factor_names(disease.risk_factor_ids),
            "consultations": self.consultation_names(disease.consultation_ids),
            "sources": self.source_dicts(disease.source_ids),
            "triples": self.triples_for_disease(disease.id),
        }

    def symptom_detail(self, symptom_id: str) -> dict[str, Any] | None:
        symptom = self.symptoms.get(symptom_id)
        if symptom is None:
            return None
        return {
            "id": symptom.id,
            "name": symptom.name,
            "type": "symptom",
            "definition": symptom.definition,
            "weight": symptom.weight,
            "emergency": symptom.emergency,
            "aliases": symptom.aliases,
            "diseases": [
                {"id": did, "name": self.diseases[did].name}
                for did in symptom.disease_ids
                if did in self.diseases
            ],
            "triples": [
                self._triple(symptom.id, "mayIndicate", did)
                for did in symptom.disease_ids
                if did in self.diseases
            ],
        }

    def risk_factor_detail(self, risk_id: str) -> dict[str, Any] | None:
        risk = self.risk_factors.get(risk_id)
        if risk is None:
            return None
        return {
            "id": risk.id,
            "name": risk.name,
            "type": "riskFactor",
            "definition": risk.definition,
            "diseases": [
                {"id": did, "name": self.diseases[did].name}
                for did in risk.disease_ids
                if did in self.diseases
            ],
            "triples": [
                self._triple(risk.id, "increasesRiskOf", did)
                for did in risk.disease_ids
                if did in self.diseases
            ],
        }

    def specialist_detail(self, specialist_id: str) -> dict[str, Any] | None:
        specialist = self.specialists.get(specialist_id)
        if specialist is None:
            return None
        return {
            "id": specialist.id,
            "name": specialist.name,
            "type": "specialist",
            "definition": specialist.definition,
            "note": specialist.note,
            "diseases": [
                {"id": did, "name": self.diseases[did].name}
                for did in specialist.disease_ids
                if did in self.diseases
            ],
            "triples": [
                self._triple(specialist.id, "commonlyEvaluates", did)
                for did in specialist.disease_ids
                if did in self.diseases
            ],
        }

    def source_detail(self, source_id: str) -> dict[str, Any] | None:
        source = self.sources.get(source_id)
        if source is None:
            return None
        return {
            **source.as_dict(),
            "type": "source",
            "diseases": [
                {"id": disease.id, "name": disease.name}
                for disease in self.diseases.values()
                if source.id in disease.source_ids
            ],
        }

    def entity_detail(self, entity_id: str) -> dict[str, Any] | None:
        entity_type = self.entity_type(entity_id)
        if entity_type == "disease":
            return self.disease_detail(entity_id)
        if entity_type == "symptom":
            return self.symptom_detail(entity_id)
        if entity_type == "riskFactor":
            return self.risk_factor_detail(entity_id)
        if entity_type == "specialist":
            return self.specialist_detail(entity_id)
        if entity_type == "source":
            return self.source_detail(entity_id)
        return None

    # -- search & statistics --------------------------------------------
    def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        key = normalise(query)
        if not key:
            return []
        results: list[dict[str, Any]] = []
        for collection, kind in (
            (self.diseases, "disease"),
            (self.symptoms, "symptom"),
            (self.risk_factors, "riskFactor"),
            (self.specialists, "specialist"),
            (self.sources, "source"),
        ):
            for entity in collection.values():  # type: ignore[union-attr]
                haystack = normalise(f"{entity.name} {entity.id}")  # type: ignore[attr-defined]
                if kind == "symptom":
                    aliases = " ".join(getattr(entity, "aliases", []))
                    haystack += " " + normalise(aliases)
                if key in haystack:
                    results.append(
                        {
                            "id": entity.id,
                            "name": entity.name,
                            "type": kind,
                            "matched_on": "name" if key in normalise(entity.name) else "alias",
                        }
                    )
        results.sort(key=lambda item: (item["type"] != "disease", len(item["name"])))
        return results[:limit]

    def stats(self) -> dict[str, int]:
        return {
            "diseases": len(self.diseases),
            "symptoms": len(self.symptoms),
            "risk_factors": len(self.risk_factors),
            "specialists": len(self.specialists),
            "sources": len(self.sources),
            # All RDF statements, including labels, definitions and provenance.
            "triples": len(self.graph),
            # Medical relationship triples used by the reasoning and query engines.
            "relationship_triples": len(self.all_triples()),
        }


@lru_cache(maxsize=1)
def get_knowledge_base() -> KnowledgeBase:
    """Load the knowledge graph once per process."""
    return KnowledgeBase()
