"""Central configuration and safety text for the application."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
KG_FILE = PROJECT_ROOT / "backend" / "knowledge_graph" / "medical_knowledge.ttl"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

APP_TITLE = "Medical Knowledge Graph & Symptom-Based Reasoning Assistant"
APP_VERSION = "1.0.0"

DISCLAIMER_TITLE = "Educational Prototype — Not a Diagnostic Tool"
DISCLAIMER_TEXT = (
    "This system provides educational information based on a structured knowledge base. "
    "It does not provide a medical diagnosis or replace professional medical advice. "
    "Users should consult a qualified healthcare professional for medical concerns."
)

SYMPTOM_CAUSE_TEXT = (
    "Symptoms can have many causes, and this prototype cannot determine the cause of "
    "symptoms or provide a diagnosis."
)

SEEK_CARE_TEXT = (
    "Seek professional medical care for persistent, severe, worsening, or concerning symptoms."
)

EMERGENCY_TEXT = (
    "If someone has severe difficulty breathing, severe chest pain, loss of consciousness, "
    "or another medical emergency, seek emergency medical care immediately."
)

PRIVACY_TEXT = (
    "This prototype does not ask for your name, phone number, email, address or medical "
    "record number. Selected symptoms are processed temporarily to produce a result and are "
    "not saved in a database or written to a log by this application."
)

NO_AI_CLAIM_TEXT = (
    "The medical content comes from public health sources and is stored as an explicit "
    "knowledge graph. Results are produced by transparent rules, not by a generative AI model."
)

# Matching configuration -----------------------------------------------------
# Weights used to combine the three transparent components of the match score.
WEIGHT_KB_COVERAGE = 0.50   # how much of the condition's known symptom profile was reported
WEIGHT_INPUT_COVERAGE = 0.35  # how much of the user's input this condition can explain
WEIGHT_RULE_SUPPORT = 0.15   # whether a named reasoning rule was satisfied

STRONG_THRESHOLD = 0.62
MODERATE_THRESHOLD = 0.42
MIN_SYMPTOMS_FOR_MATCH = 2

MAX_SYMPTOMS_PER_REQUEST = 25
MAX_RISK_FACTORS_PER_REQUEST = 25
MAX_TEXT_LENGTH = 400

LEVEL_LABELS = {
    "strong": "Strong knowledge-base match",
    "moderate": "Moderate knowledge-base match",
    "limited": "Limited knowledge-base match",
    "weak": "Single-symptom overlap",
}

DISCLAIMER_HEADER = {
    "title": DISCLAIMER_TITLE,
    "text": DISCLAIMER_TEXT,
    "symptom_cause_note": SYMPTOM_CAUSE_TEXT,
    "seek_care_note": SEEK_CARE_TEXT,
    "emergency_note": EMERGENCY_TEXT,
    "privacy_note": PRIVACY_TEXT,
    "transparency_note": NO_AI_CLAIM_TEXT,
}
