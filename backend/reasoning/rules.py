"""Transparent, data-driven reasoning rules.

Rules are stored in ``data/rules.json`` (separate from the frontend and from the
code) so that they can be read, reviewed and explained independently. A rule is a
named IF/THEN pattern:

    IF  fever AND cough AND body aches
    THEN influenza may be consistent with the reported symptoms

Rules never assert a diagnosis. They add a small, explicit amount of support to a
knowledge-base overlap score and provide the explanation shown to the user.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Iterable

from backend import config
from backend.knowledge_graph.graph_loader import KnowledgeBase


class RuleError(RuntimeError):
    """Raised when rule data is missing or does not match the knowledge graph."""


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    conditions: tuple[str, ...]
    min_conditions: int
    target: str
    strength: str
    bonus: float
    rationale: str
    caution: str = ""

    @property
    def requires_all(self) -> bool:
        return self.min_conditions >= len(self.conditions)


@dataclass
class RuleMatch:
    rule: Rule
    matched: list[str]
    missing: list[str]
    satisfied: bool

    @property
    def matched_count(self) -> int:
        return len(self.matched)


@dataclass
class SafetyRule:
    id: str
    name: str
    level: str
    if_all: tuple[str, ...]
    if_any: tuple[str, ...]
    message: str
    rationale: str
    sources: tuple[str, ...] = field(default_factory=tuple)


class RuleSet:
    """Loads and validates the reasoning rules against the knowledge graph."""

    def __init__(self, knowledge_base: KnowledgeBase) -> None:
        self.kb = knowledge_base
        self.rules: list[Rule] = []
        self.safety_rules: list[SafetyRule] = []
        self._load_rules()
        self._load_safety_rules()

    def _load_rules(self) -> None:
        path = config.DATA_DIR / "rules.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise RuleError("Reasoning rules file not found: data/rules.json") from error
        except json.JSONDecodeError as error:
            raise RuleError(f"Reasoning rules file is not valid JSON: {error}") from error

        for item in raw:
            conditions = tuple(item["conditions"])
            target = item["target"]
            if target not in self.kb.diseases:
                raise RuleError(f"Rule {item['id']} targets unknown disease '{target}'")
            for condition in conditions:
                if condition not in self.kb.symptoms:
                    raise RuleError(
                        f"Rule {item['id']} references unknown symptom '{condition}'"
                    )
            min_conditions = int(item.get("min_conditions", len(conditions)))
            if not 1 <= min_conditions <= len(conditions):
                raise RuleError(f"Rule {item['id']} has an invalid min_conditions value")
            strength = item.get("strength", "moderate")
            if strength not in {"high", "moderate", "low"}:
                raise RuleError(f"Rule {item['id']} has an invalid strength")
            self.rules.append(
                Rule(
                    id=item["id"],
                    name=item["name"],
                    conditions=conditions,
                    min_conditions=min_conditions,
                    target=target,
                    strength=strength,
                    bonus=float(item.get("bonus", 0.1)),
                    rationale=item.get("rationale", ""),
                    caution=item.get("caution", ""),
                )
            )

        if not self.rules:
            raise RuleError("No reasoning rules are defined")

    def _load_safety_rules(self) -> None:
        path = config.DATA_DIR / "safety_rules.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            # Safety rules are important but the core analysis can run without them;
            # the global emergency message is always shown by the API.
            self.safety_rules = []
            return

        for item in raw:
            conditions = [*item.get("if_all", []), *item.get("if_any", [])]
            unknown = [c for c in conditions if c not in self.kb.symptoms]
            if unknown:
                raise RuleError(
                    f"Safety rule {item['id']} references unknown symptoms: {', '.join(unknown)}"
                )
            self.safety_rules.append(
                SafetyRule(
                    id=item["id"],
                    name=item["name"],
                    level=item.get("level", "caution"),
                    if_all=tuple(item.get("if_all", [])),
                    if_any=tuple(item.get("if_any", [])),
                    message=item["message"],
                    rationale=item.get("rationale", ""),
                    sources=tuple(item.get("sources", [])),
                )
            )

    # -- evaluation ------------------------------------------------------
    def evaluate(self, reported: Iterable[str]) -> list[RuleMatch]:
        reported_set = set(reported)
        matches: list[RuleMatch] = []
        for rule in self.rules:
            matched = [c for c in rule.conditions if c in reported_set]
            missing = [c for c in rule.conditions if c not in reported_set]
            satisfied = len(matched) >= rule.min_conditions
            matches.append(
                RuleMatch(rule=rule, matched=matched, missing=missing, satisfied=satisfied)
            )
        return matches

    def fired(self, reported: Iterable[str]) -> list[RuleMatch]:
        return [match for match in self.evaluate(reported) if match.satisfied]

    def best_match_per_target(self, reported: Iterable[str]) -> dict[str, RuleMatch]:
        """Keep the strongest fired rule for each target condition."""
        best: dict[str, RuleMatch] = {}
        for match in self.fired(reported):
            current = best.get(match.rule.target)
            if current is None or (match.rule.bonus, match.matched_count) > (
                current.rule.bonus,
                current.matched_count,
            ):
                best[match.rule.target] = match
        return best

    def evaluate_safety(self, reported: Iterable[str]) -> list[dict]:
        reported_set = set(reported)
        alerts: list[dict] = []
        for rule in self.safety_rules:
            if any(condition not in reported_set for condition in rule.if_all):
                continue
            if rule.if_any and not any(condition in reported_set for condition in rule.if_any):
                continue
            alerts.append(
                {
                    "id": rule.id,
                    "name": rule.name,
                    "level": rule.level,
                    "message": rule.message,
                    "rationale": rule.rationale,
                    "matched_symptoms": self.kb.symptom_names(
                        [c for c in (*rule.if_all, *rule.if_any) if c in reported_set]
                    ),
                    "sources": self.kb.source_dicts(rule.sources),
                }
            )
        severity = {"emergency": 0, "urgent": 1, "caution": 2}
        alerts.sort(key=lambda alert: severity.get(alert["level"], 3))
        return alerts

    # -- serialisation ---------------------------------------------------
    def as_dict(self, rule: Rule) -> dict:
        return {
            "id": rule.id,
            "name": rule.name,
            "conditions": self.kb.symptom_names(rule.conditions),
            "min_conditions": rule.min_conditions,
            "target": rule.target,
            "target_name": self.kb.diseases[rule.target].name,
            "strength": rule.strength,
            "bonus": rule.bonus,
            "rationale": rule.rationale,
            "caution": rule.caution,
            "requires_all": rule.requires_all,
            "statement": self.statement(rule),
        }

    def statement(self, rule: Rule) -> str:
        """Human-readable IF/THEN form of a rule."""
        names = [self.kb.symptoms[c].name for c in rule.conditions]
        if rule.requires_all:
            condition_text = " AND ".join(names)
        else:
            condition_text = f"at least {rule.min_conditions} of: " + ", ".join(names)
        target_name = self.kb.diseases[rule.target].name
        return (
            f"IF {condition_text} THEN {target_name} may be consistent with the "
            "reported symptoms."
        )

    def as_list(self) -> list[dict]:
        return [self.as_dict(rule) for rule in self.rules]
