"""Native EDSL artifact construction and Results normalization."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .simulation import SimulationRuntimeError, build_question, question_name


class FieldingError(RuntimeError):
    """An EDSL artifact or Results package could not be built or read."""


def build_edsl_artifacts(
    instrument: dict[str, Any], participants: dict[str, dict[str, Any]], directory: Path
) -> dict[str, Any]:
    """Build git-backed Survey, AgentList, and Jobs packages."""
    try:
        from edsl import Agent, AgentList, Survey
    except ImportError as error:
        raise FieldingError("EDSL is not installed; install Treffen with the fielding extra") from error
    try:
        survey = Survey([build_question(item) for item in instrument["questions"]])
    except SimulationRuntimeError as error:
        raise FieldingError(str(error)) from error
    for group in instrument.get("groups", []):
        survey.add_question_group(question_name(group["from"]), question_name(group["to"]), group["id"])
    for rule in instrument.get("skip_rules", []):
        expression = rule["when"].replace("-", "_")
        survey.add_skip_rule(question_name(rule["question"]), expression)
    agents = []
    for participant_id in instrument["participants"]:
        participant = participants[participant_id]
        traits = {
            "participant_id": participant_id,
            "display_name": participant["display_name"],
            "role": participant.get("role"),
            "attendance_expectation": participant.get("attendance_expectation", "unknown"),
        }
        if participant.get("email"):
            traits["email"] = participant["email"]
        agents.append(Agent(name=participant["display_name"], traits=traits))
    agent_list = AgentList(agents)
    jobs = survey.by(agent_list)
    directory.mkdir(parents=True, exist_ok=True)
    paths = {
        "survey": directory / "survey.ep",
        "agent_list": directory / "agent_list.ep",
        "jobs": directory / "jobs.ep",
    }
    commits = {}
    for key, value in (("survey", survey), ("agent_list", agent_list), ("jobs", jobs)):
        info = value.git.save(paths[key], message=f"Build Treffen instrument {instrument['id']}")
        commits[key] = info.get("commit")
    schema_questions = {}
    for item in instrument["questions"]:
        settings = dict(item.get("humanize", {}))
        if "required" in item:
            settings["optional"] = not item["required"]
        schema_questions[question_name(item["id"])] = settings
    schema = {"questions": schema_questions}
    schema_path = directory / "humanize-schema.json"
    schema_path.write_text(json.dumps(schema, indent=2) + "\n")
    return {
        "paths": {key: str(value) for key, value in paths.items()},
        "commits": commits,
        "schema_path": str(schema_path),
    }


def normalize_results(path: Path, instrument_id: str) -> list[dict[str, Any]]:
    """Load a native EDSL Results package and emit stable response records."""
    try:
        from edsl import Results
        from edsl.results import Results as ResultsClass
    except ImportError as error:
        raise FieldingError("EDSL is not installed; install Treffen with the fielding extra") from error
    try:
        if path.suffix == ".ep":
            results = Results.git.load(path)
        else:
            results = Results.load(str(path))
    except Exception:
        try:
            data = json.loads(path.read_text())
            results = ResultsClass.from_dict(data)
        except Exception as error:
            raise FieldingError(f"cannot load EDSL Results from {path}: {error}") from error
    rows = []
    for index, result in enumerate(results, start=1):
        serialized = result.to_dict(add_edsl_version=False)
        agent = serialized.get("agent", {})
        traits = agent.get("traits", {})
        participant_id = traits.get("participant_id")
        rows.append(
            {
                "response_id": f"{instrument_id}/response-{index}",
                "instrument_id": instrument_id,
                "participant_id": participant_id,
                "display_name": traits.get("display_name") or agent.get("name"),
                "answers": serialized.get("answer", {}),
                "source_package": path.name,
                "source_index": index - 1,
            }
        )
    return rows
