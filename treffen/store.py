"""Durable, inspectable project storage for Treffen."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class ValidationError(ValueError):
    """A user-authored bundle or mutation is invalid."""


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open() as handle:
        return json.load(handle)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def load_state(root: Path) -> dict[str, Any]:
    state = read_json(root / ".treffen" / "cache" / "state.json")
    if state is not None:
        return state
    project = read_json(root / ".treffen" / "project.json", {})
    return {"project": project, "outcome": None, "participants": {}, "context": {}, "instruments": {}}


def save_state(root: Path, state: dict[str, Any]) -> None:
    write_json(root / ".treffen" / "cache" / "state.json", state)
    write_json(root / ".treffen" / "participants.json", list(state.get("participants", {}).values()))


def append_event(root: Path, kind: str, data: dict[str, Any]) -> Path:
    events = root / ".treffen" / "events"
    events.mkdir(parents=True, exist_ok=True)
    number = len(list(events.glob("*.json"))) + 1
    path = events / f"{number:08d}.json"
    write_json(
        path,
        {
            "schema_version": "1.0",
            "sequence": number,
            "recorded_at": datetime.now(UTC).isoformat(),
            "kind": kind,
            "data": data,
            "content_hash": digest(data),
        },
    )
    return path


def validate_identifier(value: Any, label: str) -> None:
    if (
        not isinstance(value, str)
        or not value
        or not all(character.isalnum() or character in "_-" for character in value)
    ):
        raise ValidationError(f"{label} must contain only letters, numbers, underscores, or hyphens")


def validate_meeting_bundle(bundle: dict[str, Any]) -> None:
    allowed_top = {"schema_version", "project", "outcome", "participants", "context"}
    unknown = set(bundle) - allowed_top
    if unknown:
        raise ValidationError(f"unknown meeting bundle fields: {', '.join(sorted(unknown))}")
    if bundle.get("schema_version") != "treffen.meeting-bundle/1.0":
        raise ValidationError("schema_version must be treffen.meeting-bundle/1.0")
    project = bundle.get("project")
    if (
        not isinstance(project, dict)
        or not project.get("title")
        or project.get("meeting_type") not in {"decision", "retro", "status"}
    ):
        raise ValidationError("project requires a title and meeting_type of decision, retro, or status")
    participant_ids: set[str] = set()
    for participant in bundle.get("participants", []):
        validate_identifier(participant.get("id"), "participant id")
        if participant["id"] in participant_ids:
            raise ValidationError(f"duplicate participant id: {participant['id']}")
        participant_ids.add(participant["id"])
        if not participant.get("display_name"):
            raise ValidationError("every participant requires display_name")
        if participant.get("attendance_expectation") not in {"expected", "not_expected", "unknown"}:
            raise ValidationError("attendance_expectation must be expected, not_expected, or unknown")
    outcome = bundle.get("outcome")
    if outcome and outcome.get("decision_owner") and outcome["decision_owner"] not in participant_ids:
        raise ValidationError("decision_owner must identify a participant in the bundle")
    context_ids: set[str] = set()
    for item in bundle.get("context", []):
        validate_identifier(item.get("id"), "context id")
        if item["id"] in context_ids:
            raise ValidationError(f"duplicate context id: {item['id']}")
        context_ids.add(item["id"])
        if item.get("kind") not in {"fact", "hypothesis", "constraint", "history"} or not item.get("text"):
            raise ValidationError("context requires kind fact|hypothesis|constraint|history and nonempty text")


QUESTION_TYPES = {
    "yes_no",
    "multiple_choice",
    "multiple_choice_with_other",
    "checkbox",
    "checkbox_with_other",
    "top_k",
    "rank",
    "numerical",
    "linear_scale",
    "likert_five",
    "budget",
    "matrix",
    "list",
    "file_upload",
    "compute",
    "free_text",
    "interview",
}


def validate_instrument_bundle(bundle: dict[str, Any], participant_ids: set[str]) -> None:
    if set(bundle) != {"schema_version", "instruments"}:
        raise ValidationError("instrument bundle accepts only schema_version and instruments")
    if bundle.get("schema_version") != "treffen.instrument-bundle/1.0":
        raise ValidationError("schema_version must be treffen.instrument-bundle/1.0")
    instruments = bundle.get("instruments")
    if not isinstance(instruments, list) or not instruments:
        raise ValidationError("instruments must be a nonempty list")
    seen: set[str] = set()
    for instrument in instruments:
        validate_identifier(instrument.get("id"), "instrument id")
        if instrument["id"] in seen:
            raise ValidationError(f"duplicate instrument id: {instrument['id']}")
        seen.add(instrument["id"])
        missing = set(instrument.get("participants", [])) - participant_ids
        if missing:
            raise ValidationError(f"unknown instrument participants: {', '.join(sorted(missing))}")
        if instrument.get("privacy_policy") not in {"attributed", "anonymous-shared", "organizer-private"}:
            raise ValidationError("invalid privacy_policy")
        question_ids: set[str] = set()
        for question in instrument.get("questions", []):
            validate_identifier(question.get("id"), "question id")
            if question["id"] in question_ids:
                raise ValidationError(f"duplicate question id: {question['id']}")
            question_ids.add(question["id"])
            if question.get("type") not in QUESTION_TYPES or not question.get("text"):
                raise ValidationError("each question requires supported type and nonempty text")
            if question["type"] == "interview" and (
                not question.get("interview_guide") or not question.get("max_turns")
            ):
                raise ValidationError("interview questions require interview_guide and max_turns")


def apply_meeting_bundle(root: Path, bundle: dict[str, Any], *, create: bool = False) -> dict[str, Any]:
    validate_meeting_bundle(bundle)
    state = load_state(root)
    project_input = bundle["project"]
    project = state.get("project", {})
    project.update(project_input)
    project.setdefault("id", project_input["title"].lower().replace(" ", "-"))
    project.update(schema_version="1.0", phase="consult")
    state["project"] = project
    if "outcome" in bundle:
        state["outcome"] = bundle["outcome"]
    for participant in bundle.get("participants", []):
        state.setdefault("participants", {})[participant["id"]] = participant
    for item in bundle.get("context", []):
        state.setdefault("context", {})[item["id"]] = item
    state.setdefault("instruments", {})
    write_json(root / ".treffen" / "project.json", project)
    save_state(root, state)
    append_event(root, "project.initialized" if create else "meeting_bundle.applied", bundle)
    return state


def apply_instrument_bundle(root: Path, bundle: dict[str, Any]) -> dict[str, Any]:
    state = load_state(root)
    validate_instrument_bundle(bundle, set(state.get("participants", {})))
    for instrument in bundle["instruments"]:
        state.setdefault("instruments", {})[instrument["id"]] = instrument
    save_state(root, state)
    append_event(root, "instrument_bundle.applied", bundle)
    return state
