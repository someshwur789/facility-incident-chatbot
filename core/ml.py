"""Incident classification: trained models plus safety rules that can only raise priority."""
import re
from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "classifier.joblib"

PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = ["Open", "In Progress", "On Hold", "Resolved", "Closed"]
TEAMS = {
    "Electrical": "Electrical Maintenance",
    "Plumbing": "Plumbing Services",
    "HVAC": "HVAC Technicians",
    "Elevator": "Lift Vendor / Elevator Team",
    "Fire & Safety": "EHS & Fire Safety",
    "Security": "Security Operations",
    "IT & Network": "IT Support",
    "Cleaning & Pest": "Housekeeping & Pest Control",
    "Structural & Carpentry": "Civil & Carpentry",
}
CATEGORIES = list(TEAMS)

CRITICAL_PATTERNS = re.compile(
    r"\b(on fire|there(?: is|'s) a fire|caught fire|catching fire|flames|smoke (?:is )?coming|seeing smoke|"
    r"smell of smoke|gas leak\w*|smells?(?: of)? gas|smell of gas|burning smell|something burning|"
    r"spark(?:s|ed|ing)?|electric shock|electrocut\w*|live wire|exposed (?:live )?wire|"
    r"(?:trapped|stuck) (?:in|inside) (?:the )?(?:lift|elevator)|unconscious|collapsed)\b",
    re.IGNORECASE,
)

_cache = {"mtime": None, "models": None}


def load_models():
    """Reload automatically after retraining, without restarting the app."""
    if not MODEL_PATH.exists():
        raise FileNotFoundError("Model not found. Run: python ml/generate_data.py && python ml/train.py")
    mtime = MODEL_PATH.stat().st_mtime
    if _cache["mtime"] != mtime:
        _cache.update(mtime=mtime, models=joblib.load(MODEL_PATH))
    return _cache["models"]


def classify(text):
    models = load_models()
    result = {}
    for target in ("category", "issue_type", "priority"):
        model = models[target]
        probs = model.predict_proba([text])[0]
        best = probs.argmax()
        result[target] = str(model.classes_[best])
        result[f"{target}_confidence"] = round(float(probs[best]), 3)
    result["safety_override"] = bool(CRITICAL_PATTERNS.search(text))
    if result["safety_override"]:
        result["priority"] = "Critical"
    result["team"] = TEAMS[result["category"]]
    return result
