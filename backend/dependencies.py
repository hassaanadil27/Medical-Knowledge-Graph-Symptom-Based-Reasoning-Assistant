"""Application service container and FastAPI dependency."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, Request

from backend import config
from backend.knowledge_graph.graph_loader import KnowledgeBase, get_knowledge_base
from backend.reasoning.reasoning_engine import ReasoningEngine
from backend.reasoning.rules import RuleSet, RuleError
from backend.services.nlp_service import NLPService
from backend.services.query_service import QueryService


@dataclass
class Services:
    kb: KnowledgeBase
    ruleset: RuleSet
    engine: ReasoningEngine
    query: QueryService
    nlp: NLPService

    @property
    def rules(self) -> RuleSet:
        """Readable alias used by the tests and services."""
        return self.ruleset


def build_services() -> Services:
    kb = get_knowledge_base()
    ruleset = RuleSet(kb)
    engine = ReasoningEngine(kb, ruleset)
    query = QueryService(kb, ruleset, engine)
    nlp = NLPService(kb, engine, query)
    return Services(kb=kb, ruleset=ruleset, engine=engine, query=query, nlp=nlp)


def get_services(request: Request) -> Services:
    services: Services | None = getattr(request.app.state, "services", None)
    if services is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Knowledge base unavailable. Please restart the application or check the "
                "configuration."
            ),
        )
    return services
