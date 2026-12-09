"""Build the RDF/Turtle knowledge graph from the authored JSON data files.

The JSON files in ``data/`` are the authoring format: they are easy for students to
read and edit, and every medical relationship there is tied to a public source.
This script turns them into a proper RDF graph (Turtle) that the application loads
with RDFLib at runtime.

Run from the project root:

    python scripts/build_kg.py

The generated file is ``backend/knowledge_graph/medical_knowledge.ttl``.
The script re-parses the file after writing it, so a syntax error can never be
committed silently.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_FILE = PROJECT_ROOT / "backend" / "knowledge_graph" / "medical_knowledge.ttl"

BASE = "https://medkg.group3.edu/ontology#"


def load_json(name: str) -> list[dict]:
    with (DATA_DIR / name).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def ttl_string(value: str) -> str:
    """Escape a Python string for use as a Turtle literal."""
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
        .replace("\t", " ")
    )
    return f'"{escaped}"'


def build() -> int:
    diseases = load_json("diseases.json")
    symptoms = load_json("symptoms.json")
    risk_factors = load_json("risk_factors.json")
    specialists = load_json("specialists.json")
    sources = load_json("sources.json")

    lines: list[str] = []
    add = lines.append

    add("# =====================================================================")
    add("# Medical Knowledge Graph - Educational Prototype")
    add("# Group 3: Awais Khan, M Hassaan Adil")
    add("#")
    add("# GENERATED FILE - do not edit by hand.")
    add("# Edit the JSON files in data/ and run: python scripts/build_kg.py")
    add("#")
    add("# The graph contains source-supported medical facts (symptoms, risk")
    add("# factors and usual consultation routes for 20 common conditions) plus")
    add("# inverse relations derived by this script (mayIndicate, increasesRiskOf,")
    add("# commonlyEvaluates). No relationship is invented here: every disease")
    add("# entity links to the public medical sources that support it.")
    add("# =====================================================================")
    add("")
    add("@prefix med:  <" + BASE + "> .")
    add("@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .")
    add("@prefix owl:  <http://www.w3.org/2002/07/owl#> .")
    add("@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .")
    add("")
    add("med:KnowledgeBase a owl:Ontology ;")
    add('    rdfs:label "Medical Knowledge Graph and Symptom-Based Reasoning Assistant" ;')
    add(
        '    rdfs:comment "Educational knowledge base of 20 common conditions, their symptoms, risk factors and usual consultation routes. Not a diagnostic resource." ;'
    )
    add('    med:disclaimer "Educational prototype only. This knowledge base does not provide a medical diagnosis and must not be used for clinical decisions." .')
    add("")
    add("# ---------------------------------------------------------------------")
    add("# 1. Medical sources (provenance)")
    add("# ---------------------------------------------------------------------")
    for source in sources:
        add(f"med:{source['id']} a med:Source ;")
        add(f"    rdfs:label {ttl_string(source['name'])} ;")
        add(f"    med:identifier {ttl_string(source['id'])} ;")
        add(f"    med:publisher {ttl_string(source['publisher'])} ;")
        add(f"    med:url {ttl_string(source['url'])} ;")
        add(f"    med:accessed {ttl_string(source['accessed'])} ;")
        add(f"    med:supports {ttl_string(source['supports'])} .")
        add("")

    add("# ---------------------------------------------------------------------")
    add("# 2. Symptoms")
    add("# ---------------------------------------------------------------------")
    for symptom in symptoms:
        disease_links = sorted(
            disease["id"] for disease in diseases if symptom["id"] in disease["symptoms"]
        )
        add(f"med:{symptom['id']} a med:Symptom ;")
        add(f"    rdfs:label {ttl_string(symptom['name'])} ;")
        add(f"    med:identifier {ttl_string(symptom['id'])} ;")
        add(f"    med:definition {ttl_string(symptom['definition'])} ;")
        add(f"    med:symptomWeight {symptom['weight']} ;")
        for alias in symptom.get("aliases", []):
            add(f"    med:alias {ttl_string(alias)} ;")
        if symptom.get("emergency"):
            add("    med:isEmergencyWarning true ;")
        if disease_links:
            add("    med:mayIndicate " + ", ".join(f"med:{d}" for d in disease_links) + " .")
        else:
            add("    med:mayIndicate med:KnowledgeBase . # no disease link in this prototype")
        add("")

    add("# ---------------------------------------------------------------------")
    add("# 3. Risk factors")
    add("# ---------------------------------------------------------------------")
    for risk in risk_factors:
        disease_links = sorted(
            disease["id"] for disease in diseases if risk["id"] in disease["risk_factors"]
        )
        add(f"med:{risk['id']} a med:RiskFactor ;")
        add(f"    rdfs:label {ttl_string(risk['name'])} ;")
        add(f"    med:identifier {ttl_string(risk['id'])} ;")
        add(f"    med:definition {ttl_string(risk['definition'])} ;")
        if disease_links:
            add("    med:increasesRiskOf " + ", ".join(f"med:{d}" for d in disease_links) + " .")
        else:
            add("    med:increasesRiskOf med:KnowledgeBase . # no disease link in this prototype")
        add("")

    add("# ---------------------------------------------------------------------")
    add("# 4. Recommended consultation routes")
    add("# ---------------------------------------------------------------------")
    for specialist in specialists:
        disease_links = sorted(
            disease["id"]
            for disease in diseases
            if specialist["id"] in disease["consultations"]
        )
        add(f"med:{specialist['id']} a med:Specialist ;")
        add(f"    rdfs:label {ttl_string(specialist['name'])} ;")
        add(f"    med:identifier {ttl_string(specialist['id'])} ;")
        add(f"    med:definition {ttl_string(specialist['definition'])} ;")
        add(f"    med:note {ttl_string(specialist['note'])} ;")
        if disease_links:
            add("    med:commonlyEvaluates " + ", ".join(f"med:{d}" for d in disease_links) + " .")
        else:
            add("    med:commonlyEvaluates med:KnowledgeBase . # no disease link in this prototype")
        add("")

    add("# ---------------------------------------------------------------------")
    add("# 5. Diseases and their relationships")
    add("# ---------------------------------------------------------------------")
    for disease in diseases:
        add(f"med:{disease['id']} a med:Disease ;")
        add(f"    rdfs:label {ttl_string(disease['name'])} ;")
        add(f"    med:identifier {ttl_string(disease['id'])} ;")
        add(f"    med:definition {ttl_string(disease['definition'])} ;")
        add(
            "    med:hasSymptom "
            + ", ".join(f"med:{symptom_id}" for symptom_id in disease["symptoms"])
            + " ;"
        )
        if disease["risk_factors"]:
            add(
                "    med:hasRiskFactor "
                + ", ".join(f"med:{risk_id}" for risk_id in disease["risk_factors"])
                + " ;"
            )
        add(
            "    med:recommendedConsultation "
            + ", ".join(f"med:{specialist_id}" for specialist_id in disease["consultations"])
            + " ;"
        )
        add(
            "    med:hasSource "
            + ", ".join(f"med:{source_id}" for source_id in disease["sources"])
            + " ;"
        )
        add(f"    med:note {ttl_string(disease['note'])} ;")
        add(f"    med:whenToSeekCare {ttl_string(disease['when_to_seek_care'])} .")
        add("")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text("\n".join(lines), encoding="utf-8")

    # Round-trip validation: fail loudly if the generated Turtle cannot be parsed.
    from rdflib import Graph

    graph = Graph()
    graph.parse(OUTPUT_FILE, format="turtle")
    if len(graph) == 0:
        raise RuntimeError("Generated knowledge graph is empty")

    print(f"Wrote {OUTPUT_FILE.relative_to(PROJECT_ROOT)}")
    print(f"Diseases      : {len(diseases)}")
    print(f"Symptoms      : {len(symptoms)}")
    print(f"Risk factors  : {len(risk_factors)}")
    print(f"Specialists   : {len(specialists)}")
    print(f"Sources       : {len(sources)}")
    print(f"RDF triples   : {len(graph)}")
    print("Turtle parsed successfully.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(build())
    except Exception as error:  # pragma: no cover - build tool diagnostics
        print(f"Knowledge graph build failed: {error}", file=sys.stderr)
        sys.exit(1)
