"""REST API routes.

Every endpoint is read-only apart from the analysis/query POSTs, which process
their input in memory and store nothing. No endpoint accepts personal data.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend import config
from backend.dependencies import Services, get_services
from backend.models.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    NLQRequest,
    SparqlRequest,
    TripleQueryRequest,
)

router = APIRouter(prefix="/api", tags=["medical-knowledge-graph"])


def _not_found(kind: str, value: str) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=f"{kind} '{value}' is not represented in the knowledge base.",
    )


def _require_disease(services: Services, value: str):
    resolved = services.kb.resolve_entity(value)
    if not resolved or resolved[0] != "disease":
        raise _not_found("Condition", value)
    return services.kb.diseases[resolved[1]]


def _require_symptom(services: Services, value: str):
    symptom_id = services.kb.resolve_symptom(value)
    if symptom_id is None:
        raise _not_found("Symptom", value)
    return services.kb.symptoms[symptom_id]


# -- system ----------------------------------------------------------------
@router.get("/health", response_model=HealthResponse, summary="Application health")
def health(services: Services = Depends(get_services)) -> dict[str, Any]:
    return {
        "status": "ok",
        "version": config.APP_VERSION,
        "knowledge_base": "loaded",
        "triple_count": services.kb.stats()["triples"],
    }


@router.get("/meta", summary="Project metadata, statistics and safety text")
def meta(services: Services = Depends(get_services)) -> dict[str, Any]:
    return services.query.meta()


@router.get("/stats", summary="Knowledge-base statistics")
def stats(services: Services = Depends(get_services)) -> dict[str, int]:
    return services.query.stats()


@router.get("/disclaimer", summary="Safety, privacy and emergency text")
def disclaimer() -> dict[str, Any]:
    return config.DISCLAIMER_HEADER


# -- diseases --------------------------------------------------------------
@router.get("/diseases", summary="List all conditions")
def diseases(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.diseases()


@router.get("/diseases/{disease_id}", summary="One condition with all relationships")
def disease(disease_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    condition = _require_disease(services, disease_id)
    return services.kb.disease_detail(condition.id) or {}


@router.get("/diseases/{disease_id}/symptoms", summary="Symptoms of a condition")
def disease_symptoms(disease_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    condition = _require_disease(services, disease_id)
    return {
        "condition": {"id": condition.id, "name": condition.name},
        "symptoms": services.kb.symptom_names(condition.symptom_ids),
        "triples": [
            services.kb._triple(condition.id, "hasSymptom", sid)
            for sid in condition.symptom_ids
        ],
    }


@router.get("/diseases/{disease_id}/risk-factors", summary="Risk factors of a condition")
def disease_risk_factors(disease_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    condition = _require_disease(services, disease_id)
    return {
        "condition": {"id": condition.id, "name": condition.name},
        "risk_factors": services.kb.risk_factor_names(condition.risk_factor_ids),
        "triples": [
            services.kb._triple(condition.id, "hasRiskFactor", rid)
            for rid in condition.risk_factor_ids
        ],
        "note": (
            "Risk factors describe associations in populations. They are not symptoms and do "
            "not establish that a person has the condition."
        ),
    }


@router.get("/diseases/{disease_id}/consultations", summary="Usual consultation routes")
def disease_consultations(disease_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    condition = _require_disease(services, disease_id)
    return {
        "condition": {"id": condition.id, "name": condition.name},
        "consultations": services.kb.consultation_names(condition.consultation_ids),
        "statement": (
            "For educational purposes, this condition is commonly evaluated by a general "
            "physician or relevant specialist."
        ),
    }


@router.get("/diseases/{disease_id}/triples", summary="Supporting triples for a condition")
def disease_triples(disease_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    condition = _require_disease(services, disease_id)
    return {
        "condition": {"id": condition.id, "name": condition.name},
        "triples": services.kb.triples_for_disease(condition.id),
        "sources": services.kb.source_dicts(condition.source_ids),
    }


# -- symptoms, risk factors, specialists ----------------------------------
@router.get("/symptoms", summary="List all symptoms with aliases and weights")
def symptoms(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.symptoms()


@router.get("/symptoms/{symptom_id}", summary="One symptom and the conditions it may indicate")
def symptom(symptom_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    resolved = _require_symptom(services, symptom_id)
    return services.kb.symptom_detail(resolved.id) or {}


@router.get("/symptoms/{symptom_id}/diseases", summary="Conditions linked to a symptom")
def symptom_diseases(symptom_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    resolved = _require_symptom(services, symptom_id)
    detail = services.kb.symptom_detail(resolved.id) or {}
    return {
        "symptom": {"id": resolved.id, "name": resolved.name},
        "diseases": detail.get("diseases", []),
        "triples": detail.get("triples", []),
    }


@router.get("/risk-factors", summary="List all risk factors")
def risk_factors(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.risk_factors()


@router.get("/specialists", summary="List all consultation specialties")
def specialists(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.specialists()


# -- rules, sources, demos ------------------------------------------------
@router.get("/rules", summary="All transparent reasoning rules")
def rules(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.rules_list()


@router.get("/safety-rules", summary="Emergency and urgency advisory rules")
def safety_rules(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.safety_rules()


@router.get("/sources", summary="Public medical sources with URLs and access dates")
def sources(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.sources()


@router.get("/demo-cases", summary="Predefined demonstration cases")
def demo_cases(services: Services = Depends(get_services)) -> list[dict[str, Any]]:
    return services.query.demo()


# -- exploration -----------------------------------------------------------
@router.get("/search", summary="Search conditions, symptoms, risk factors and specialists")
def search(
    q: str = Query(min_length=1, max_length=80),
    limit: int = Query(default=20, ge=1, le=50),
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    results = services.kb.search(q, limit=limit)
    if not results:
        return {
            "query": q,
            "count": 0,
            "results": [],
            "message": "This term is not currently represented in the knowledge base.",
        }
    return {"query": q, "count": len(results), "results": results}


@router.get("/entities/{entity_id}", summary="Detail for any knowledge-base entity")
def entity(entity_id: str, services: Services = Depends(get_services)) -> dict[str, Any]:
    resolved = services.kb.resolve_entity(entity_id)
    detail = services.kb.entity_detail(resolved[1]) if resolved else None
    if detail is None:
        raise _not_found("Entity", entity_id)
    return detail


@router.get("/graph", summary="Graph elements for visualisation")
def graph(
    focus: str | None = Query(default=None, max_length=80),
    depth: int = Query(default=1, ge=0, le=2),
    view: str = Query(default="overview", pattern="^(overview|full)$"),
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    return services.query.graph(focus=focus, depth=depth, view=view)


@router.post("/query", summary="Query triples by subject, relationship and object")
def query_triples(
    payload: TripleQueryRequest,
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    wildcards = {"", "?", "any", "*"}
    supplied = [
        value
        for value in (payload.subject, payload.predicate, payload.object)
        if value and value.strip().lower() not in wildcards
    ]
    if not supplied:
        raise HTTPException(
            status_code=400,
            detail=(
                "Provide at least one of subject, relationship or object. Use '?' or leave a "
                "field empty to mean 'any'."
            ),
        )
    result = services.query.triples(
        subject=payload.subject, predicate=payload.predicate, obj=payload.object
    )
    if result["count"] == 0:
        result["message"] = (
            "No triple matched this pattern. Check the entity names or try a different "
            "relationship."
        )
    return result


@router.post("/sparql", summary="Run a read-only SPARQL SELECT or ASK query")
def sparql(payload: SparqlRequest, services: Services = Depends(get_services)) -> dict[str, Any]:
    try:
        return services.query.sparql(payload.query)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:  # rdflib raises many parser/query exception types
        message = str(error).splitlines()[0][:300]
        raise HTTPException(
            status_code=400, detail=f"SPARQL query could not be executed: {message}"
        ) from error


@router.post("/nlq", summary="Ask a question using the deterministic question parser")
def nlq(payload: NLQRequest, services: Services = Depends(get_services)) -> dict[str, Any]:
    return services.nlp.ask(payload.question)


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyse reported symptoms with transparent rules",
)
def analyze(payload: AnalyzeRequest, services: Services = Depends(get_services)) -> dict[str, Any]:
    if not payload.symptoms:
        raise HTTPException(
            status_code=400, detail="Please select at least one symptom before analysis."
        )
    return services.engine.analyze(payload.symptoms, payload.risk_factors)
