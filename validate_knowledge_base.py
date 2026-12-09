"""Knowledge-base data-quality validator.

Usage (from the project root):

    python validate_knowledge_base.py
    python validate_knowledge_base.py --check-urls

Checks performed
----------------
* all JSON files are valid and ids are unique
* every disease has symptoms, risk factors, consultations, sources and a definition
* every symptom has a definition, a positive weight and at least one linked disease
* every relationship points to an entity that exists
* the generated Turtle graph matches the authored JSON data
* there are no duplicate triples
* reasoning rules reference existing symptoms and conditions
* safety rules reference existing symptoms
* source URLs are https and (optionally) reachable

Exit code 0 means the knowledge base is consistent; 1 means errors were found.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend import config  # noqa: E402
from backend.knowledge_graph.graph_loader import KnowledgeBase  # noqa: E402

DATA_FILES = {
    "diseases": "diseases.json",
    "symptoms": "symptoms.json",
    "risk_factors": "risk_factors.json",
    "specialists": "specialists.json",
    "sources": "sources.json",
    "rules": "rules.json",
    "safety_rules": "safety_rules.json",
    "demo_cases": "demo_cases.json",
}


class Validator:
    def __init__(self, check_urls: bool = False) -> None:
        self.check_urls = check_urls
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.data: dict[str, list[dict]] = {}
        self.urls_checked = 0
        self.status: dict[str, str] = {}

    # -- helpers ---------------------------------------------------------
    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def load_json(self) -> None:
        for key, filename in DATA_FILES.items():
            path = config.DATA_DIR / filename
            if not path.exists():
                self.error(f"Missing data file: data/{filename}")
                self.data[key] = []
                continue
            try:
                self.data[key] = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as error:
                self.error(f"data/{filename} is not valid JSON: {error}")
                self.data[key] = []

    def ids(self, key: str) -> list[str]:
        return [item.get("id", "") for item in self.data[key]]

    # -- checks ----------------------------------------------------------
    def check_ids(self) -> None:
        for key in ("diseases", "symptoms", "risk_factors", "specialists", "sources", "rules", "safety_rules", "demo_cases"):
            ids = self.ids(key)
            if not ids:
                self.error(f"{key}: no entities found")
            duplicates = [item for item, count in Counter(ids).items() if count > 1]
            if duplicates:
                self.error(f"{key}: duplicate ids: {', '.join(duplicates)}")
            blank = [item for item in self.data[key] if not item.get("id")]
            if blank:
                self.error(f"{key}: {len(blank)} entit(ies) without an id")

        all_ids = [
            *self.ids("diseases"),
            *self.ids("symptoms"),
            *self.ids("risk_factors"),
            *self.ids("specialists"),
            *self.ids("sources"),
        ]
        clashes = [item for item, count in Counter(all_ids).items() if count > 1]
        if clashes:
            self.error(f"ids reused across entity types: {', '.join(clashes)}")

    def check_diseases(self) -> None:
        symptom_ids = set(self.ids("symptoms"))
        risk_ids = set(self.ids("risk_factors"))
        specialist_ids = set(self.ids("specialists"))
        source_ids = set(self.ids("sources"))

        for disease in self.data["diseases"]:
            label = disease.get("id", "<unknown>")
            if not disease.get("name"):
                self.error(f"disease '{label}' has no name")
            if len(disease.get("definition", "")) < 20:
                self.error(f"disease '{label}' has a missing or very short definition")
            if not disease.get("symptoms"):
                self.error(f"disease '{label}' has no symptoms")
            if not disease.get("risk_factors"):
                self.warn(f"disease '{label}' has no risk factors")
            if not disease.get("consultations"):
                self.error(f"disease '{label}' has no recommended consultation")
            if not disease.get("sources"):
                self.error(f"disease '{label}' has no sources")
            if not disease.get("when_to_seek_care"):
                self.warn(f"disease '{label}' has no 'when to seek care' guidance")

            for symptom_id in disease.get("symptoms", []):
                if symptom_id not in symptom_ids:
                    self.error(f"disease '{label}' links to unknown symptom '{symptom_id}'")
            for risk_id in disease.get("risk_factors", []):
                if risk_id not in risk_ids:
                    self.error(f"disease '{label}' links to unknown risk factor '{risk_id}'")
            for specialist_id in disease.get("consultations", []):
                if specialist_id not in specialist_ids:
                    self.error(f"disease '{label}' links to unknown specialist '{specialist_id}'")
            for source_id in disease.get("sources", []):
                if source_id not in source_ids:
                    self.error(f"disease '{label}' links to unknown source '{source_id}'")
            if len(set(disease.get("symptoms", []))) != len(disease.get("symptoms", [])):
                self.error(f"disease '{label}' contains a duplicate symptom link")

    def check_symptoms(self) -> None:
        disease_ids = set(self.ids("diseases"))
        used_by: dict[str, int] = Counter()
        for disease in self.data["diseases"]:
            for symptom_id in disease.get("symptoms", []):
                used_by[symptom_id] += 1

        for symptom in self.data["symptoms"]:
            label = symptom.get("id", "<unknown>")
            if not symptom.get("name"):
                self.error(f"symptom '{label}' has no name")
            if len(symptom.get("definition", "")) < 10:
                self.error(f"symptom '{label}' has a missing or very short definition")
            weight = symptom.get("weight")
            if not isinstance(weight, (int, float)) or not 0.5 <= weight <= 3.0:
                self.error(f"symptom '{label}' has an invalid weight: {weight!r}")
            if not symptom.get("aliases"):
                self.warn(f"symptom '{label}' has no search aliases")
            if used_by[label] == 0:
                self.error(f"symptom '{label}' is not linked to any disease")
            if symptom.get("emergency") and used_by[label] == 0:
                self.warn(f"emergency symptom '{label}' is unused")

    def check_risk_factors_and_specialists(self) -> None:
        for risk in self.data["risk_factors"]:
            label = risk.get("id", "<unknown>")
            if len(risk.get("definition", "")) < 10:
                self.error(f"risk factor '{label}' has a missing or very short definition")
            if not any(label in disease.get("risk_factors", []) for disease in self.data["diseases"]):
                self.error(f"risk factor '{label}' is not linked to any disease")

        for specialist in self.data["specialists"]:
            label = specialist.get("id", "<unknown>")
            if len(specialist.get("definition", "")) < 10:
                self.error(f"specialist '{label}' has a missing or very short definition")
            if not any(label in disease.get("consultations", []) for disease in self.data["diseases"]):
                self.error(f"specialist '{label}' is not linked to any disease")

    def check_sources(self) -> None:
        today = date.today().isoformat()
        for source in self.data["sources"]:
            label = source.get("id", "<unknown>")
            url = source.get("url", "")
            if not url.startswith("https://"):
                self.error(f"source '{label}' does not use an https URL")
            if not source.get("publisher"):
                self.error(f"source '{label}' has no publisher")
            if not source.get("supports"):
                self.error(f"source '{label}' does not say what it supports")
            accessed = source.get("accessed", "")
            if not accessed:
                self.error(f"source '{label}' has no access date")
            elif accessed > today:
                self.warn(f"source '{label}' has a future access date: {accessed}")

    def check_rules(self) -> None:
        disease_ids = set(self.ids("diseases"))
        symptom_ids = set(self.ids("symptoms"))
        rule_ids = self.ids("rules")

        for rule in self.data["rules"]:
            label = rule.get("id", "<unknown>")
            if rule.get("target") not in disease_ids:
                self.error(f"rule '{label}' targets unknown disease '{rule.get('target')}'")
            conditions = rule.get("conditions", [])
            if not conditions:
                self.error(f"rule '{label}' has no conditions")
            for condition in conditions:
                if condition not in symptom_ids:
                    self.error(f"rule '{label}' references unknown symptom '{condition}'")
            minimum = rule.get("min_conditions", len(conditions))
            if not 1 <= minimum <= len(conditions):
                self.error(f"rule '{label}' has an invalid min_conditions value")
            bonus = rule.get("bonus", 0)
            if not 0 <= bonus <= 0.2:
                self.error(f"rule '{label}' has an invalid bonus: {bonus}")
            if not rule.get("rationale"):
                self.warn(f"rule '{label}' has no rationale text")

        for rule in self.data["safety_rules"]:
            label = rule.get("id", "<unknown>")
            conditions = [*rule.get("if_all", []), *rule.get("if_any", [])]
            if not conditions:
                self.error(f"safety rule '{label}' has no trigger symptoms")
            for condition in conditions:
                if condition not in symptom_ids:
                    self.error(f"safety rule '{label}' references unknown symptom '{condition}'")
            if rule.get("level") not in {"emergency", "urgent", "caution"}:
                self.error(f"safety rule '{label}' has an invalid level")
            for source_id in rule.get("sources", []):
                if source_id not in set(self.ids("sources")):
                    self.error(f"safety rule '{label}' references unknown source '{source_id}'")

        # Rules should cover every condition in an educational demo graph.
        targeted = {rule.get("target") for rule in self.data["rules"]}
        for disease_id in sorted(disease_ids - targeted):
            self.warn(f"disease '{disease_id}' has no reasoning rule")

        if len(rule_ids) < 15:
            self.warn("fewer than 15 reasoning rules")

    def check_demo_cases(self) -> None:
        symptom_ids = set(self.ids("symptoms"))
        risk_ids = set(self.ids("risk_factors"))
        for demo in self.data["demo_cases"]:
            label = demo.get("id", "<unknown>")
            if not demo.get("symptoms"):
                self.error(f"demo case '{label}' has no symptoms")
            for symptom_id in demo.get("symptoms", []):
                if symptom_id not in symptom_ids:
                    self.error(f"demo case '{label}' references unknown symptom '{symptom_id}'")
            for risk_id in demo.get("risk_factors", []):
                if risk_id not in risk_ids:
                    self.error(f"demo case '{label}' references unknown risk factor '{risk_id}'")

    def check_graph(self) -> None:
        try:
            kb = KnowledgeBase()
        except Exception as error:
            self.error(f"Knowledge graph could not be loaded: {error}")
            return

        self.kb = kb
        if len(kb.diseases) != len(self.data["diseases"]):
            self.error(
                f"TTL has {len(kb.diseases)} diseases but JSON has {len(self.data['diseases'])}. "
                "Run: python scripts/build_kg.py"
            )
        if len(kb.symptoms) != len(self.data["symptoms"]):
            self.error(
                f"TTL has {len(kb.symptoms)} symptoms but JSON has {len(self.data['symptoms'])}. "
                "Run: python scripts/build_kg.py"
            )

        for disease in self.data["diseases"]:
            graph_disease = kb.diseases.get(disease["id"])
            if graph_disease is None:
                self.error(f"disease '{disease['id']}' is missing from the TTL graph")
                continue
            if set(graph_disease.symptom_ids) != set(disease["symptoms"]):
                self.error(f"TTL symptom links for '{disease['id']}' do not match JSON")
            if set(graph_disease.source_ids) != set(disease["sources"]):
                self.error(f"TTL sources for '{disease['id']}' do not match JSON")

        triples = list(kb.graph)
        if len(triples) != len(set(triples)):
            self.error("The RDF graph contains duplicate triples")

        graph_duplicates = Counter(
            (triple["subject_id"], triple["predicate"], triple["object_id"])
            for triple in kb.all_triples()
        )
        duplicates = [triple for triple, count in graph_duplicates.items() if count > 1]
        if duplicates:
            self.error(f"{len(duplicates)} duplicated medical relationship triple(s)")

    def check_source_urls(self) -> None:
        if not self.check_urls:
            return
        for source in self.data["sources"]:
            url = source.get("url", "")
            if not url.startswith("https://"):
                continue
            self.urls_checked += 1
            try:
                request = Request(url, method="HEAD", headers={"User-Agent": "medkg-validator/1.0"})
                with urlopen(request, timeout=10) as response:  # noqa: S310 - fixed https URLs
                    if response.status >= 400:
                        self.error(f"source '{source['id']}' returned HTTP {response.status}")
            except HTTPError as error:
                # Some publishers reject HEAD requests even though the page exists.
                if error.code in {403, 405}:
                    self.warn(f"source '{source['id']}' blocked an automated check (HTTP {error.code})")
                else:
                    self.error(f"source '{source['id']}' returned HTTP {error.code}")
            except (URLError, TimeoutError) as error:
                self.warn(f"source '{source['id']}' could not be reached: {error}")

    # -- reporting -------------------------------------------------------
    def run(self) -> bool:
        self.load_json()
        sections = [
            ("ids", self.check_ids),
            ("diseases", self.check_diseases),
            ("symptoms", self.check_symptoms),
            ("risk_factors", self.check_risk_factors_and_specialists),
            ("sources", self.check_sources),
            ("rules", self.check_rules),
            ("demos", self.check_demo_cases),
            ("graph", self.check_graph),
            ("urls", self.check_source_urls),
        ]
        for name, check in sections:
            before = len(self.errors)
            check()
            self.status[name] = "FAIL" if len(self.errors) > before else "OK"
        return not self.errors

    def mark(self, name: str) -> str:
        return self.status.get(name, "OK")

    def report(self) -> None:
        kb = getattr(self, "kb", None)
        print()
        print("Knowledge Base Validation")
        print("-------------------------")
        print(f"Diseases:           {len(self.data['diseases']):>4}  {self.mark('diseases')}")
        print(f"Symptoms:           {len(self.data['symptoms']):>4}  {self.mark('symptoms')}")
        print(f"Risk factors:       {len(self.data['risk_factors']):>4}  {self.mark('risk_factors')}")
        print(f"Specialists:        {len(self.data['specialists']):>4}  {self.mark('risk_factors')}")
        print(f"Reasoning rules:    {len(self.data['rules']):>4}  {self.mark('rules')}")
        print(f"Safety rules:       {len(self.data['safety_rules']):>4}  {self.mark('rules')}")
        print(f"Demo cases:         {len(self.data['demo_cases']):>4}  {self.mark('demos')}")
        print(f"Sources:            {len(self.data['sources']):>4}  {self.mark('sources')}")
        if kb:
            print(f"RDF triples:        {len(kb.graph):>4}  {self.mark('graph')}")
            print(f"Medical relations:  {len(kb.all_triples()):>4}  {self.mark('graph')}")
        if self.check_urls:
            print(f"URLs checked:       {self.urls_checked:>4}  {self.mark('urls')}")
        print()

        if self.warnings:
            print(f"Warnings ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"  ! {warning}")
            print()

        if self.errors:
            print(f"Validation failed with {len(self.errors)} error(s):")
            for error in self.errors:
                print(f"  x {error}")
            print()
            return

        print("Validation successful. No errors found.")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

    parser = argparse.ArgumentParser(description="Validate the medical knowledge base.")
    parser.add_argument(
        "--check-urls",
        action="store_true",
        help="also request each source URL (slower, needs internet)",
    )
    args = parser.parse_args()

    validator = Validator(check_urls=args.check_urls)
    ok = validator.run()
    validator.report()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
