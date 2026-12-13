"""The functions the LLM can call. All validation lives here, not in the prompt."""
import os

from . import db
from .ml import CATEGORIES, PRIORITIES, STATUSES, TEAMS, classify

VAGUE = {"", "unknown", "n/a", "na", "none", "not specified", "not provided", "unspecified", "somewhere", "here"}


def emergency_message():
    contact = os.getenv("EMERGENCY_CONTACT", "your site security desk or 112")
    return (f"⚠️ **This may be an emergency.** Keep clear of the hazard, warn people nearby and call "
            f"{contact} now. Do not wait for the ticket to be picked up.")


def _match(value, allowed, name):
    if value is None:
        return None
    for option in allowed:
        if option.lower() == str(value).strip().lower():
            return option
    raise ValueError(f"Invalid {name} '{value}'. Allowed: {', '.join(allowed)}")


def create_incident(description, location, issue_type=None, category=None, priority=None,
                    allow_duplicate=False, reported_by="anonymous"):
    description, location = str(description).strip(), str(location).strip()
    if len(description) < 5:
        return {"error": "Ask the user to describe the problem."}
    if location.lower() in VAGUE:
        return {"error": "Location is required. Ask the user where the problem is."}

    guess = classify(description)
    llm_category = _match(category, CATEGORIES, "category")
    llm_priority = _match(priority, PRIORITIES, "priority")
    # The trained model decides; the LLM's view is used when the model is unsure.
    final_category = guess["category"]
    if llm_category and guess["category_confidence"] < 0.5:
        final_category = llm_category
    # Priority can be raised by the LLM but never lowered below the model or safety rules.
    final_priority = max(guess["priority"], llm_priority or "Low", key=PRIORITIES.index)

    if not allow_duplicate:
        same = db.search(category=final_category, open_only=True)
        same = [i for i in same if i["location"].lower() == location.lower()]
        if same:
            return {"possible_duplicate": _brief(same[0]),
                    "message": "An open incident of this category exists at this location. Ask the user whether "
                               "it is the same problem. If it is different, call again with allow_duplicate=true."}

    if final_category != guess["category"] or not issue_type:
        issue_type = guess["issue_type"] if final_category == guess["category"] else f"{final_category} issue"
    incident = db.create(description=description, location=location[:200], issue_type=str(issue_type)[:80],
                         category=final_category, priority=final_priority, team=TEAMS[final_category],
                         status="Open", reported_by=reported_by[:100],
                         confidence=guess["category_confidence"])
    result = {"created": incident}
    if final_priority == "Critical":
        result["safety_warning"] = emergency_message()
    if guess["category_confidence"] < 0.5:
        result["note"] = "Low classification confidence; ask staff to verify the category."
    return result


def _brief(incident):
    keys = ("incident_id", "status", "priority", "category", "team", "location", "description")
    return {k: incident[k] for k in keys}


def get_incident(incident_id):
    incident = db.get(incident_id)
    return {"incident": incident} if incident else {"error": f"No incident found with ID {incident_id}."}


def search_incidents(query=None, status=None, category=None, priority=None, location=None,
                     open_only=False, limit=10):
    rows = db.search(query=query, status=_match(status, STATUSES, "status"),
                     category=_match(category, CATEGORIES, "category"),
                     priority=_match(priority, PRIORITIES, "priority"),
                     location=location, open_only=open_only, limit=max(1, min(int(limit), 25)))
    return {"count": len(rows), "incidents": [_brief(r) for r in rows]}


def update_incident(incident_id, status=None, priority=None, category=None, location=None,
                    description=None, note=None, verified=False, changed_by="anonymous"):
    changes = {}
    if status:
        changes["status"] = _match(status, STATUSES, "status")
    if priority:
        changes["priority"] = _match(priority, PRIORITIES, "priority")
    if category:
        changes["category"] = _match(category, CATEGORIES, "category")
        changes["team"] = TEAMS[changes["category"]]
    if location and location.strip().lower() not in VAGUE:
        changes["location"] = location.strip()[:200]
    if description and description.strip():
        changes["description"] = description.strip()
    if not changes and not note and not verified:
        return {"error": "Nothing to update."}
    # A human correcting the classification makes the ticket a training example.
    verified = verified or bool(priority or category)
    incident = db.update(incident_id, changes, note=note, changed_by=changed_by, verified=verified)
    return {"updated": incident} if incident else {"error": f"No incident found with ID {incident_id}."}


FUNCTIONS = {f.__name__: f for f in (create_incident, get_incident, search_incidents, update_incident)}


def execute(name, arguments, user="anonymous"):
    """Run a tool call. Identity comes from the app, never from the model."""
    if name not in FUNCTIONS:
        return {"error": f"Unknown tool {name}"}
    args = {k: v for k, v in (arguments or {}).items() if k not in ("reported_by", "changed_by", "verified")}
    if name == "create_incident":
        args["reported_by"] = user
    if name == "update_incident":
        args["changed_by"] = user
    try:
        return FUNCTIONS[name](**args)
    except (TypeError, ValueError) as exc:
        return {"error": str(exc)}


def _tool(name, description, properties, required=()):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": list(required)}}}


_text = {"type": "string"}
_status = {"type": "string", "enum": STATUSES}
_priority = {"type": "string", "enum": PRIORITIES}
_category = {"type": "string", "enum": CATEGORIES}

SCHEMAS = [
    _tool("create_incident", "Log a new facility incident. Only call once the user has given a real location.",
          {"description": {"type": "string", "description": "The problem in the user's own words, in English"},
           "location": {"type": "string", "description": "Building, floor, room or area"},
           "issue_type": _text, "category": _category, "priority": _priority,
           "allow_duplicate": {"type": "boolean"}},
          ["description", "location"]),
    _tool("get_incident", "Fetch one incident with its history.", {"incident_id": _text}, ["incident_id"]),
    _tool("search_incidents", "List or search incidents.",
          {"query": _text, "status": _status, "category": _category, "priority": _priority,
           "location": _text, "open_only": {"type": "boolean"}, "limit": {"type": "integer"}}),
    _tool("update_incident", "Change an existing incident or add a note.",
          {"incident_id": _text, "status": _status, "priority": _priority, "category": _category,
           "location": _text, "description": _text, "note": _text}, ["incident_id"]),
]
