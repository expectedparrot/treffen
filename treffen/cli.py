"""Treffen's agent-first command-line surface."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import click

from . import __version__
from .fielding import FieldingError, build_edsl_artifacts, normalize_results
from .simulation import (
    SimulationRuntimeError,
    build_shared_brief,
    render_transcript_html,
    run_conversation,
    run_instrument,
    run_prompt,
    save_results,
)
from .store import (
    ValidationError,
    append_event,
    apply_instrument_bundle,
    apply_meeting_bundle,
    digest,
    load_state,
    read_json,
    save_state,
    validate_instrument_bundle,
    validate_meeting_bundle,
    write_json,
)

MEETING_TYPES = ("decision", "retro", "status")


def envelope(command: str, data: dict[str, Any]) -> dict[str, Any]:
    data = data.copy()
    return {
        "schema_version": "1.0",
        "command": command,
        "status": "ok",
        "data": data,
        "artifacts": data.pop("artifacts", []),
        "warnings": data.pop("warnings", []),
        "errors": [],
        "next_steps": data.pop("next_steps", []),
    }


def emit(command: str, data: dict[str, Any], *, human: bool) -> None:
    payload = envelope(command, data)
    if human:
        click.echo(payload["data"].get("message", json.dumps(payload["data"], indent=2)))
        return
    click.echo(json.dumps(payload))


def fail(command: str, code: str, message: str, hint: str, *, human: bool) -> None:
    if human:
        raise click.ClickException(f"{message} {hint}")
    click.echo(
        json.dumps(
            {
                "schema_version": "1.0",
                "command": command,
                "status": "error",
                "data": {},
                "artifacts": [],
                "warnings": [],
                "errors": [{"code": code, "message": message, "hint": hint}],
                "next_steps": [],
            }
        )
    )
    raise click.exceptions.Exit(1)


def project_root(start: Path) -> Path | None:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".treffen" / "project.json").is_file():
            return candidate
    return None


def configured_directory(ctx: click.Context) -> Path:
    return Path(ctx.find_root().obj.get("directory") or Path.cwd())


def load_project(ctx: click.Context, command: str) -> tuple[Path, dict[str, Any]]:
    requested = configured_directory(ctx)
    root = project_root(requested)
    if root is None:
        fail(
            command,
            "project_not_found",
            f"No Treffen project was found from {requested.resolve()}.",
            "Run `treffen init <meeting-dir> --title ... --type ...` first.",
            human=ctx.find_root().obj["human"],
        )
    with (root / ".treffen" / "project.json").open() as handle:
        return root, json.load(handle)


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "meeting"


def next_action(root: Path | None, project: dict[str, Any] | None) -> dict[str, Any]:
    if root is None or project is None:
        return {
            "phase": "setup",
            "blocked": False,
            "action": {
                "kind": "organizer_input",
                "requires_approval": False,
                "prompt": (
                    "Ask the organizer for the meeting title, whether it is a decision, retrospective, "
                    "or status sync, when it occurs, its duration, and the outcome it must produce."
                ),
                "then": "Run `treffen init <meeting-dir> --title <title> --type decision|retro|status`.",
            },
            "reason": "No Treffen meeting project exists in this directory or its parents.",
            "warnings": [],
            "message": (
                "No meeting project exists yet. Ask the organizer for the title, meeting type, timing, "
                "duration, and required outcome; then initialize it with `treffen init`."
            ),
        }

    state = load_state(root)
    missing = []
    if not state.get("outcome"):
        missing.append("outcome")
    if not state.get("participants"):
        missing.append("participants")
    if not state.get("context"):
        missing.append("context")
    draft = root / ".treffen" / "plan" / "draft.json"
    plan_approved = root / ".treffen" / "plan" / "approved.json"
    if not plan_approved.exists():
        if not missing and not draft.exists():
            return {
                "phase": "consult",
                "blocked": False,
                "action": {"kind": "local_command", "requires_approval": False, "commands": ["treffen plan propose"]},
                "reason": "The consultation has enough structured input to draft an elicitation plan.",
                "warnings": [],
                "project": project,
                "message": "Consultation inputs are ready. Run `treffen plan propose`, review the draft, then approve it.",
            }
        if draft.exists():
            return {
                "phase": "consult",
                "blocked": False,
                "action": {"kind": "approval", "requires_approval": True, "commands": ["treffen plan approve"]},
                "reason": "A draft elicitation plan awaits organizer approval.",
                "warnings": [],
                "project": project,
                "message": "Review the draft plan with the organizer. Run `treffen plan approve` only after explicit approval.",
            }
        return {
            "phase": "consult",
            "blocked": False,
            "action": {
                "kind": "organizer_input",
                "requires_approval": False,
                "prompt": (
                    "Conduct the consultation: establish the required outcome, accountable owner, known facts, "
                    "hypotheses, constraints, suspected disagreements, participants, privacy, and what would make "
                    "the meeting unnecessary."
                ),
                "then": "Record the consultation as a meeting bundle and obtain plan approval.",
            },
            "reason": f"The meeting is missing consultation fields: {', '.join(missing)}.",
            "warnings": [],
            "project": project,
            "message": (
                f"Continue consultation for “{project['title']}”. Establish the outcome, owner, context, "
                "participants, privacy, and cancellation condition before proposing collection."
            ),
        }

    instruments = state.get("instruments", {})
    if not instruments:
        return {
            "phase": "elicit",
            "blocked": False,
            "action": {
                "kind": "local_command",
                "requires_approval": False,
                "prompt": "Create an instrument bundle, then apply it with `treffen apply --input <bundle.json>`.",
            },
            "reason": "The plan is approved but no instruments are defined.",
            "warnings": [],
            "project": project,
            "message": "Define the approved surveys or interviews in an instrument bundle, then apply it.",
        }
    built = all(
        (root / ".treffen" / "collection" / instrument_id / "manifest.json").exists() for instrument_id in instruments
    )
    if not built:
        return {
            "phase": "elicit",
            "blocked": False,
            "action": {"kind": "local_command", "requires_approval": False, "commands": ["treffen collection build"]},
            "reason": "Approved instruments have not been built.",
            "warnings": [],
            "project": project,
            "message": "Build the collection artifacts with `treffen collection build`, then inspect their manifests.",
        }
    raw_packages = [path for key in instruments for path in (root / ".treffen" / "collection" / key / "raw").glob("*")]
    run = latest_synthesis(root)
    if raw_packages and not run:
        return {
            "phase": "synthesize",
            "blocked": False,
            "action": {
                "kind": "agent_analysis",
                "requires_approval": False,
                "prompt": "Analyze the ingested packages into structured, cited findings; then run `treffen synthesis build --input <findings.json>`.",
            },
            "reason": "Responses are present but no synthesis has been recorded.",
            "warnings": ["Every non-gap finding must cite response evidence."],
            "project": project,
            "message": "Create evidence-backed findings from the ingested responses. Unsupported prose will be rejected.",
        }
    if run:
        findings = read_json(run / "findings.json", [])
        pending = [item["id"] for item in findings if item.get("review_status") == "pending"]
        if pending:
            return {
                "phase": "synthesize",
                "blocked": False,
                "action": {
                    "kind": "approval",
                    "requires_approval": True,
                    "prompt": f"Review pending findings: {', '.join(pending)}.",
                },
                "reason": "Candidate findings require organizer review.",
                "warnings": [],
                "project": project,
                "message": "Review each candidate finding with `treffen synthesis review <id> --approve|--reject`.",
            }
        design_directory = latest_design(root)
        if not design_directory:
            return {
                "phase": "design",
                "blocked": False,
                "action": {"kind": "local_command", "requires_approval": False, "commands": ["treffen design build"]},
                "reason": "Findings are reviewed and meeting materials have not been built.",
                "warnings": [],
                "project": project,
                "message": "Build the agenda, pre-read, fix-its, and recommendation from reviewed findings.",
            }
        if not (design_directory / "approval.json").exists():
            return {
                "phase": "design",
                "blocked": False,
                "action": {"kind": "approval", "requires_approval": True, "commands": ["treffen design approve"]},
                "reason": "Participant-facing materials await organizer approval.",
                "warnings": [],
                "project": project,
                "message": "Review the design artifacts with the organizer before approving them.",
            }
        if not (root / ".treffen" / "closeout" / "approval.json").exists():
            return {
                "phase": "close_out",
                "blocked": False,
                "action": {
                    "kind": "organizer_input",
                    "requires_approval": False,
                    "prompt": "After the meeting, add notes with `treffen closeout add-notes <path>`.",
                },
                "reason": "The meeting design is approved; close-out remains.",
                "warnings": [],
                "project": project,
                "message": "After the meeting, add notes and build the decision record.",
            }
        return {
            "phase": "complete",
            "blocked": False,
            "action": None,
            "reason": "The meeting workflow is closed out.",
            "warnings": [],
            "project": project,
            "message": "This Treffen project is complete.",
        }
    return {
        "phase": "elicit",
        "blocked": False,
        "action": {
            "kind": "execution_choice",
            "requires_approval": True,
            "commands": [f"ep humanize preview --survey .treffen/collection/{key}/survey.ep" for key in instruments],
            "then": "After organizer approval, create the Humanize survey and register its UUID.",
            "simulation_command": "treffen simulate survey --model <model>",
        },
        "reason": "Collection artifacts are built and await review before external execution.",
        "warnings": ["Do not deploy, email, or run paid models without explicit organizer approval."],
        "project": project,
        "message": "Collection artifacts are ready. Use Humanize for real participants or `treffen simulate survey` for personas.",
    }


@click.group(invoke_without_command=True)
@click.option("--human", "-H", is_flag=True, help="Render output for a person instead of emitting JSON.")
@click.option("-C", "directory", type=click.Path(path_type=Path), help="Start project discovery in this directory.")
@click.version_option(__version__, prog_name="treffen")
@click.pass_context
def cli(ctx: click.Context, human: bool, directory: Path | None) -> None:
    """Prepare meetings before they happen."""
    ctx.ensure_object(dict)
    ctx.obj.update(human=human, directory=directory)
    if ctx.invoked_subcommand is None:
        emit(
            "treffen",
            {
                "message": "Treffen prepares meetings before they happen. Run `treffen agent next` for guidance.",
                "commands": ["agent next", "next", "guide", "init", "version"],
            },
            human=human,
        )


@cli.command()
@click.argument("meeting_dir", type=click.Path(path_type=Path))
@click.option("--type", "meeting_type", type=click.Choice(MEETING_TYPES))
@click.option("--title")
@click.option("--scheduled-at")
@click.option("--duration-minutes", type=click.IntRange(min=1))
@click.option("--input", "input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--dry-run", is_flag=True)
@click.pass_context
def init(
    ctx: click.Context,
    meeting_dir: Path,
    meeting_type: str | None,
    title: str | None,
    scheduled_at: str | None,
    duration_minutes: int | None,
    input_path: Path | None,
    dry_run: bool,
) -> None:
    """Create one meeting project in MEETING_DIR."""
    command = "treffen init"
    root = meeting_dir.resolve()
    metadata = root / ".treffen"
    if metadata.exists():
        fail(
            command,
            "project_exists",
            f"{root} already contains .treffen bookkeeping.",
            "Choose another directory.",
            human=ctx.obj["human"],
        )
    if input_path:
        bundle = read_json(input_path)
        try:
            validate_meeting_bundle(bundle)
        except ValidationError as error:
            fail(command, "validation_error", str(error), "Correct the input bundle and retry.", human=ctx.obj["human"])
        project_input = bundle["project"]
        title = project_input["title"]
        meeting_type = project_input["meeting_type"]
        scheduled_at = project_input.get("scheduled_at")
        duration_minutes = project_input.get("duration_minutes")
    elif not title or not meeting_type:
        fail(
            command,
            "missing_options",
            "Provide --input or both --title and --type.",
            "See `treffen init --help`.",
            human=ctx.obj["human"],
        )
    if scheduled_at:
        try:
            datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
        except ValueError:
            fail(
                command,
                "invalid_datetime",
                "--scheduled-at must be ISO 8601.",
                "For example: 2026-08-13T14:00:00-04:00",
                human=ctx.obj["human"],
            )
    project = {
        "id": slugify(title),
        "title": title,
        "meeting_type": meeting_type,
        "scheduled_at": scheduled_at,
        "duration_minutes": duration_minutes,
        "schema_version": "1.0",
        "phase": "consult",
    }
    if dry_run:
        emit(
            command,
            {"message": "Input is valid; no files were written.", "project": project, "dry_run": True},
            human=ctx.obj["human"],
        )
        return
    for relative in ("events", "cache", "plan", "collection", "synthesis", "privacy", "design", "closeout"):
        (metadata / relative).mkdir(parents=True, exist_ok=True)
    bundle = (
        bundle
        if input_path
        else {
            "schema_version": "treffen.meeting-bundle/1.0",
            "project": {
                "title": title,
                "meeting_type": meeting_type,
                "scheduled_at": scheduled_at,
                "duration_minutes": duration_minutes,
            },
        }
    )
    state = apply_meeting_bundle(root, bundle, create=True)
    project = state["project"]
    action = next_action(root, project)
    emit(
        command,
        {
            "message": f"Initialized Treffen project at {root}.",
            "project": project,
            "next": action,
            "artifacts": [str(metadata / "project.json")],
        },
        human=ctx.obj["human"],
    )


@cli.command()
@click.pass_context
def guide(ctx: click.Context) -> None:
    """Show the workflow and current project phase."""
    requested = configured_directory(ctx)
    root = project_root(requested)
    project = None
    if root:
        with (root / ".treffen" / "project.json").open() as handle:
            project = json.load(handle)
    current = next_action(root, project)
    emit(
        "treffen guide",
        {
            "message": f"Consult → elicit → synthesize → design → close out. Current phase: {current['phase']}.",
            "phases": ["consult", "elicit", "synthesize", "design", "close_out"],
            "current": current,
        },
        human=ctx.obj["human"],
    )


def emit_next(ctx: click.Context, command: str) -> None:
    requested = configured_directory(ctx)
    root = project_root(requested)
    project = None
    if root:
        with (root / ".treffen" / "project.json").open() as handle:
            project = json.load(handle)
    emit(command, next_action(root, project), human=ctx.find_root().obj["human"])


@cli.command("next")
@click.pass_context
def next_command(ctx: click.Context) -> None:
    """Return the smallest currently valid action or checkpoint."""
    emit_next(ctx, "treffen next")


@cli.group()
def agent() -> None:
    """Commands intended for a calling coding agent."""


@agent.command("next")
@click.pass_context
def agent_next(ctx: click.Context) -> None:
    """Return authoritative guidance for the calling agent."""
    emit_next(ctx, "treffen agent next")


@cli.command("apply")
@click.option("--input", "input_path", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--dry-run", is_flag=True)
@click.pass_context
def apply_command(ctx: click.Context, input_path: Path, dry_run: bool) -> None:
    """Atomically apply a meeting or instrument bundle."""
    root, _ = load_project(ctx, "treffen apply")
    bundle = read_json(input_path)
    try:
        if bundle.get("schema_version") == "treffen.meeting-bundle/1.0":
            validate_meeting_bundle(bundle)
            kind = "meeting"
        elif bundle.get("schema_version") == "treffen.instrument-bundle/1.0":
            validate_instrument_bundle(bundle, set(load_state(root).get("participants", {})))
            kind = "instrument"
        else:
            raise ValidationError("unrecognized schema_version")
    except (AttributeError, ValidationError) as error:
        fail("treffen apply", "validation_error", str(error), "Correct the bundle and retry.", human=ctx.obj["human"])
    if not dry_run:
        state = apply_meeting_bundle(root, bundle) if kind == "meeting" else apply_instrument_bundle(root, bundle)
    else:
        state = load_state(root)
    verb = "Validated" if dry_run else "Applied"
    emit(
        "treffen apply",
        {"message": f"{verb} {kind} bundle.", "dry_run": dry_run, "state": state},
        human=ctx.obj["human"],
    )


@cli.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Show project readiness and the next action."""
    root, project = load_project(ctx, "treffen status")
    state = load_state(root)
    emit(
        "treffen status",
        {
            "message": f"{project['title']}: {next_action(root, project)['phase']}",
            "state": state,
            "next": next_action(root, project),
        },
        human=ctx.obj["human"],
    )


@cli.command()
@click.argument(
    "section", required=False, type=click.Choice(["project", "plan", "state", "participants", "instruments"])
)
@click.pass_context
def show(ctx: click.Context, section: str | None) -> None:
    """Show current project data."""
    root, _ = load_project(ctx, "treffen show")
    state = load_state(root)
    if section == "plan":
        value = read_json(root / ".treffen" / "plan" / "approved.json") or read_json(
            root / ".treffen" / "plan" / "draft.json"
        )
    elif section and section != "state":
        value = state.get(section)
    else:
        value = state
    emit(
        "treffen show",
        {"message": json.dumps(value, indent=2), "section": section or "state", "value": value},
        human=ctx.obj["human"],
    )


@cli.command("log")
@click.pass_context
def log_command(ctx: click.Context) -> None:
    """Show the immutable semantic event log."""
    root, _ = load_project(ctx, "treffen log")
    events = [read_json(path) for path in sorted((root / ".treffen" / "events").glob("*.json"))]
    emit("treffen log", {"message": f"{len(events)} events", "events": events}, human=ctx.obj["human"])


@cli.group()
def participant() -> None:
    """Manage meeting participants."""


@participant.command("add")
@click.argument("participant_id")
@click.option("--name", required=True)
@click.option("--role")
@click.option("--email")
@click.option("--attendance", type=click.Choice(["expected", "not_expected", "unknown"]), default="unknown")
@click.pass_context
def participant_add(
    ctx: click.Context, participant_id: str, name: str, role: str | None, email: str | None, attendance: str
) -> None:
    root, _ = load_project(ctx, "treffen participant add")
    state = load_state(root)
    if participant_id in state.get("participants", {}):
        fail(
            "treffen participant add",
            "duplicate_id",
            f"Participant {participant_id} already exists.",
            "Use a unique id.",
            human=ctx.obj["human"],
        )
    item = {
        "id": participant_id,
        "display_name": name,
        "role": role,
        "email": email,
        "attendance_expectation": attendance,
    }
    state.setdefault("participants", {})[participant_id] = item
    save_state(root, state)
    append_event(root, "participant.added", item)
    emit("treffen participant add", {"message": f"Added {name}.", "participant": item}, human=ctx.obj["human"])


@participant.command("list")
@click.pass_context
def participant_list(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen participant list")
    items = list(load_state(root).get("participants", {}).values())
    emit(
        "treffen participant list",
        {"message": f"{len(items)} participants", "participants": items},
        human=ctx.obj["human"],
    )


@cli.group()
def context() -> None:
    """Manage facts, hypotheses, constraints, and history."""


@context.command("add")
@click.option("--kind", type=click.Choice(["fact", "hypothesis", "constraint", "history"]), required=True)
@click.option("--text", "text_value", required=True)
@click.option("--source")
@click.option("--id", "context_id")
@click.pass_context
def context_add(ctx: click.Context, kind: str, text_value: str, source: str | None, context_id: str | None) -> None:
    root, _ = load_project(ctx, "treffen context add")
    state = load_state(root)
    context_id = context_id or f"{kind}-{len(state.get('context', {})) + 1}"
    item = {"id": context_id, "kind": kind, "text": text_value, "source": source}
    state.setdefault("context", {})[context_id] = item
    save_state(root, state)
    append_event(root, "context.added", item)
    emit("treffen context add", {"message": f"Added {kind} {context_id}.", "context": item}, human=ctx.obj["human"])


@cli.group()
def outcome() -> None:
    """Manage the required meeting outcome."""


@outcome.command("set")
@click.option("--text", "text_value", required=True)
@click.option("--decision-owner")
@click.pass_context
def outcome_set(ctx: click.Context, text_value: str, decision_owner: str | None) -> None:
    root, _ = load_project(ctx, "treffen outcome set")
    state = load_state(root)
    if decision_owner and decision_owner not in state.get("participants", {}):
        fail(
            "treffen outcome set",
            "unknown_participant",
            f"Unknown decision owner {decision_owner}.",
            "Add the participant first.",
            human=ctx.obj["human"],
        )
    item = {"text": text_value, "decision_owner": decision_owner}
    state["outcome"] = item
    save_state(root, state)
    append_event(root, "outcome.set", item)
    emit("treffen outcome set", {"message": "Recorded the required outcome.", "outcome": item}, human=ctx.obj["human"])


@cli.group()
def plan() -> None:
    """Propose and approve the elicitation plan."""


@plan.command("propose")
@click.pass_context
def plan_propose(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen plan propose")
    state = load_state(root)
    missing = [key for key in ("outcome", "participants", "context") if not state.get(key)]
    if missing:
        fail(
            "treffen plan propose",
            "consultation_incomplete",
            f"Missing: {', '.join(missing)}.",
            "Complete consultation first.",
            human=ctx.obj["human"],
        )
    draft = {
        "schema_version": "1.0",
        "revision": digest(state),
        "meeting_type": state["project"]["meeting_type"],
        "outcome": state["outcome"],
        "participants": list(state["participants"].values()),
        "status": "draft",
    }
    path = root / ".treffen" / "plan" / "draft.json"
    write_json(path, draft)
    append_event(root, "plan.proposed", {"revision": draft["revision"]})
    emit(
        "treffen plan propose",
        {"message": "Drafted an elicitation plan for organizer review.", "plan": draft, "artifacts": [str(path)]},
        human=ctx.obj["human"],
    )


@plan.command("approve")
@click.option("--revision")
@click.pass_context
def plan_approve(ctx: click.Context, revision: str | None) -> None:
    root, _ = load_project(ctx, "treffen plan approve")
    draft_path = root / ".treffen" / "plan" / "draft.json"
    draft = read_json(draft_path)
    if not draft:
        fail(
            "treffen plan approve",
            "plan_missing",
            "No draft plan exists.",
            "Run `treffen plan propose` first.",
            human=ctx.obj["human"],
        )
    if revision and revision != draft["revision"]:
        fail(
            "treffen plan approve",
            "stale_revision",
            "The requested revision is stale.",
            "Review the current draft.",
            human=ctx.obj["human"],
        )
    approved = {**draft, "status": "approved", "approved_at": datetime.now().astimezone().isoformat()}
    path = root / ".treffen" / "plan" / "approved.json"
    write_json(path, approved)
    append_event(root, "plan.approved", {"revision": approved["revision"]})
    emit(
        "treffen plan approve",
        {"message": "Approved the elicitation plan.", "plan": approved, "artifacts": [str(path)]},
        human=ctx.obj["human"],
    )


@cli.group()
def collection() -> None:
    """Build local collection artifacts and register external work."""


@collection.command("build")
@click.option("--instrument", "instrument_id")
@click.pass_context
def collection_build(ctx: click.Context, instrument_id: str | None) -> None:
    root, _ = load_project(ctx, "treffen collection build")
    state = load_state(root)
    if not (root / ".treffen" / "plan" / "approved.json").exists():
        fail(
            "treffen collection build",
            "approval_required",
            "The plan is not approved.",
            "Review and approve it first.",
            human=ctx.obj["human"],
        )
    instruments = state.get("instruments", {})
    selected = (
        {instrument_id: instruments[instrument_id]}
        if instrument_id in instruments
        else instruments
        if instrument_id is None
        else {}
    )
    if not selected:
        fail(
            "treffen collection build",
            "instrument_missing",
            "No matching instrument exists.",
            "Apply an instrument bundle first.",
            human=ctx.obj["human"],
        )
    artifacts = []
    for key, instrument in selected.items():
        directory = root / ".treffen" / "collection" / key
        try:
            built = build_edsl_artifacts(instrument, state.get("participants", {}), directory)
        except FieldingError as error:
            fail(
                "treffen collection build",
                "fielding_error",
                str(error),
                "Install the fielding extra or correct the instrument.",
                human=ctx.obj["human"],
            )
        survey = Path(built["paths"]["survey"])
        agent_list = Path(built["paths"]["agent_list"])
        jobs = Path(built["paths"]["jobs"])
        schema = Path(built["schema_path"])
        manifest = {
            "schema_version": "1.0",
            "instrument_id": key,
            "input_hash": digest(instrument),
            "plan_revision": read_json(root / ".treffen" / "plan" / "approved.json").get("revision"),
            "expected_responses": len(instrument["participants"]),
            "privacy_policy": instrument["privacy_policy"],
            "artifacts": {
                "survey": str(survey),
                "agent_list": str(agent_list),
                "jobs": str(jobs),
                "schema": str(schema),
            },
            "git_commits": built["commits"],
            "preview_command": f"ep humanize preview --survey {survey}",
            "create_command": f"ep humanize create --jobs {jobs} --schema {schema} --name {json.dumps(state['project']['title'] + ' — ' + key)}",
            "status_command": "ep humanize status <human-survey-uuid>",
            "respondents_command": "ep humanize respondents <human-survey-uuid>",
            "responses_command": f"ep humanize responses <human-survey-uuid> --output {key}-responses.ep",
            "requires_organizer_approval": True,
        }
        manifest_path = directory / "manifest.json"
        write_json(manifest_path, manifest)
        artifacts.extend([str(survey), str(agent_list), str(jobs), str(schema), str(manifest_path)])
    append_event(root, "collection.built", {"instruments": list(selected)})
    emit(
        "treffen collection build",
        {"message": f"Built {len(selected)} collection instrument(s).", "artifacts": artifacts},
        human=ctx.obj["human"],
    )


@collection.command("register")
@click.argument("instrument_id")
@click.option("--human-survey", required=True)
@click.pass_context
def collection_register(ctx: click.Context, instrument_id: str, human_survey: str) -> None:
    root, _ = load_project(ctx, "treffen collection register")
    directory = root / ".treffen" / "collection" / instrument_id
    if not (directory / "manifest.json").exists():
        fail(
            "treffen collection register",
            "collection_missing",
            f"Instrument {instrument_id} is not built.",
            "Build it first.",
            human=ctx.obj["human"],
        )
    remote = {"human_survey_uuid": human_survey, "registered_at": datetime.now().astimezone().isoformat()}
    path = directory / "remote.json"
    write_json(path, remote)
    append_event(root, "collection.registered", {"instrument_id": instrument_id, **remote})
    emit(
        "treffen collection register",
        {"message": f"Registered Humanize survey for {instrument_id}.", "remote": remote, "artifacts": [str(path)]},
        human=ctx.obj["human"],
    )


def run_ep(command: list[str]) -> dict[str, Any]:
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode:
        raise FieldingError(completed.stderr.strip() or completed.stdout.strip() or "Expected Parrot command failed")
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise FieldingError(f"Expected Parrot returned non-JSON output: {completed.stdout.strip()}") from error


def find_uuid(value: Any) -> str | None:
    if isinstance(value, dict):
        for key in ("human_survey_uuid", "uuid", "id"):
            if isinstance(value.get(key), str):
                return value[key]
        for child in value.values():
            found = find_uuid(child)
            if found:
                return found
    if isinstance(value, list):
        for child in value:
            found = find_uuid(child)
            if found:
                return found
    return None


@collection.command("deploy")
@click.argument("instrument_id")
@click.option("--approve", is_flag=True, help="Confirm explicit organizer approval for external creation.")
@click.option("--name")
@click.pass_context
def collection_deploy(ctx: click.Context, instrument_id: str, approve: bool, name: str | None) -> None:
    """Create an approved Humanize survey and register its UUID."""
    root, project = load_project(ctx, "treffen collection deploy")
    directory = root / ".treffen" / "collection" / instrument_id
    manifest = read_json(directory / "manifest.json")
    if not manifest:
        fail(
            "treffen collection deploy",
            "collection_missing",
            f"Instrument {instrument_id} is not built.",
            "Build it first.",
            human=ctx.obj["human"],
        )
    if not approve:
        fail(
            "treffen collection deploy",
            "approval_required",
            "External Humanize creation requires explicit organizer approval.",
            "Review the Survey, AgentList, schema, and manifest; then rerun with --approve.",
            human=ctx.obj["human"],
        )
    command = [
        "ep",
        "humanize",
        "create",
        "--jobs",
        manifest["artifacts"]["jobs"],
        "--schema",
        manifest["artifacts"]["schema"],
        "--name",
        name or f"{project['title']} — {instrument_id}",
    ]
    try:
        result = run_ep(command)
        human_survey = find_uuid(result)
        if not human_survey:
            raise FieldingError("Humanize creation succeeded but no survey UUID was returned")
    except FieldingError as error:
        fail(
            "treffen collection deploy",
            "external_execution_error",
            str(error),
            "Check `ep auth status` and retry; successful prior creation can be recovered with `collection register`.",
            human=ctx.obj["human"],
        )
    remote = {
        "human_survey_uuid": human_survey,
        "created_at": datetime.now().astimezone().isoformat(),
        "create_response": result,
    }
    path = directory / "remote.json"
    write_json(path, remote)
    append_event(root, "collection.deployed", {"instrument_id": instrument_id, "human_survey_uuid": human_survey})
    emit(
        "treffen collection deploy",
        {
            "message": f"Created and registered Humanize survey {human_survey}.",
            "remote": remote,
            "artifacts": [str(path)],
        },
        human=ctx.obj["human"],
    )


@collection.command("remote-status")
@click.argument("instrument_id")
@click.pass_context
def collection_remote_status(ctx: click.Context, instrument_id: str) -> None:
    """Fetch current Humanize status without mutating workflow state."""
    root, _ = load_project(ctx, "treffen collection remote-status")
    remote = read_json(root / ".treffen" / "collection" / instrument_id / "remote.json")
    if not remote:
        fail(
            "treffen collection remote-status",
            "registration_missing",
            "No Humanize UUID is registered.",
            "Deploy or register the instrument first.",
            human=ctx.obj["human"],
        )
    try:
        result = run_ep(["ep", "humanize", "status", remote["human_survey_uuid"]])
    except FieldingError as error:
        fail(
            "treffen collection remote-status",
            "external_execution_error",
            str(error),
            "Check authentication and network access.",
            human=ctx.obj["human"],
        )
    emit(
        "treffen collection remote-status",
        {"message": f"Fetched status for {instrument_id}.", "remote_status": result},
        human=ctx.obj["human"],
    )


@collection.command("respondents")
@click.argument("instrument_id")
@click.option("--output", type=click.Path(dir_okay=False, path_type=Path))
@click.pass_context
def collection_respondents(ctx: click.Context, instrument_id: str, output: Path | None) -> None:
    """Fetch tracked respondent records; output may contain bearer URLs."""
    root, _ = load_project(ctx, "treffen collection respondents")
    directory = root / ".treffen" / "collection" / instrument_id
    remote = read_json(directory / "remote.json")
    if not remote:
        fail(
            "treffen collection respondents",
            "registration_missing",
            "No Humanize UUID is registered.",
            "Deploy or register the instrument first.",
            human=ctx.obj["human"],
        )
    try:
        result = run_ep(["ep", "humanize", "respondents", remote["human_survey_uuid"]])
    except FieldingError as error:
        fail(
            "treffen collection respondents",
            "external_execution_error",
            str(error),
            "Check authentication and network access.",
            human=ctx.obj["human"],
        )
    path = output or directory / "respondents.json"
    path = path if path.is_absolute() else root / path
    write_json(path, result)
    data = result.get("data", {}) if isinstance(result, dict) else {}
    respondent_records = data.get("respondents", []) if isinstance(data, dict) else data
    emit(
        "treffen collection respondents",
        {
            "message": "Saved sensitive respondent records without printing their contents.",
            "count": len(respondent_records) if isinstance(respondent_records, list) else None,
            "artifacts": [str(path)],
            "warnings": ["Respondent records may contain bearer URLs; do not publish this file."],
        },
        human=ctx.obj["human"],
    )


@collection.command("ingest")
@click.argument("instrument_id")
@click.option(
    "--results",
    "result_paths",
    multiple=True,
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
)
@click.pass_context
def collection_ingest(ctx: click.Context, instrument_id: str, result_paths: tuple[Path, ...]) -> None:
    root, _ = load_project(ctx, "treffen collection ingest")
    try:
        artifacts, response_count = ingest_results(root, instrument_id, result_paths)
    except FieldingError as error:
        fail(
            "treffen collection ingest",
            "results_invalid",
            str(error),
            "Provide a valid EDSL Results .ep, .json, or .json.gz package.",
            human=ctx.obj["human"],
        )
    append_event(
        root,
        "collection.ingested",
        {"instrument_id": instrument_id, "files": artifacts, "responses": response_count},
    )
    emit(
        "treffen collection ingest",
        {
            "message": f"Ingested {len(result_paths)} immutable result package(s) and normalized {response_count} responses.",
            "instrument_id": instrument_id,
            "responses": response_count,
            "artifacts": artifacts,
            "warnings": ["Raw packages are organizer-private and are never exported directly."],
        },
        human=ctx.obj["human"],
    )


def ingest_results(root: Path, instrument_id: str, result_paths: tuple[Path, ...]) -> tuple[list[str], int]:
    """Copy immutable Results packages and merge their normalized rows."""
    directory = root / ".treffen" / "collection" / instrument_id
    if not (directory / "manifest.json").exists():
        raise FieldingError(f"instrument {instrument_id} is not built")
    artifacts = []
    normalized = []
    for source in result_paths:
        content_hash = digest({"bytes": source.read_bytes().hex()})
        target = directory / "raw" / f"{content_hash[:16]}-{source.name}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        artifacts.append(str(target))
        try:
            rows = normalize_results(target, instrument_id)
        except FieldingError as error:
            target.unlink(missing_ok=True)
            raise error
        for row in rows:
            row["source_hash"] = content_hash
        normalized.extend(rows)
    normalized_path = directory / "normalized.jsonl"
    existing = []
    if normalized_path.exists():
        existing = [json.loads(line) for line in normalized_path.read_text().splitlines() if line.strip()]
    known = {(item["source_hash"], item["source_index"]) for item in existing}
    merged = existing + [item for item in normalized if (item["source_hash"], item["source_index"]) not in known]
    normalized_path.write_text("".join(json.dumps(item, sort_keys=True) + "\n" for item in merged))
    artifacts.append(str(normalized_path))
    return artifacts, len(normalized)


@collection.command("fetch")
@click.argument("instrument_id")
@click.option("--output", type=click.Path(dir_okay=False, path_type=Path))
@click.pass_context
def collection_fetch(ctx: click.Context, instrument_id: str, output: Path | None) -> None:
    """Retrieve Humanize responses and ingest the native EDSL Results package."""
    root, _ = load_project(ctx, "treffen collection fetch")
    directory = root / ".treffen" / "collection" / instrument_id
    remote = read_json(directory / "remote.json")
    if not remote:
        fail(
            "treffen collection fetch",
            "registration_missing",
            "No Humanize UUID is registered.",
            "Deploy or register the instrument first.",
            human=ctx.obj["human"],
        )
    result_path = output or directory / "downloads" / "responses.ep"
    result_path = result_path if result_path.is_absolute() else root / result_path
    result_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        run_ep(
            [
                "ep",
                "humanize",
                "responses",
                remote["human_survey_uuid"],
                "--output",
                str(result_path),
            ]
        )
        artifacts, response_count = ingest_results(root, instrument_id, (result_path,))
    except FieldingError as error:
        fail(
            "treffen collection fetch",
            "external_execution_error",
            str(error),
            "Check authentication, Humanize status, and the returned Results package.",
            human=ctx.obj["human"],
        )
    append_event(
        root,
        "collection.fetched",
        {"instrument_id": instrument_id, "files": artifacts, "responses": response_count},
    )
    emit(
        "treffen collection fetch",
        {
            "message": f"Fetched and normalized {response_count} Humanize responses.",
            "instrument_id": instrument_id,
            "responses": response_count,
            "artifacts": artifacts,
            "warnings": ["Raw packages are organizer-private and are never exported directly."],
        },
        human=ctx.obj["human"],
    )


@collection.command("status")
@click.pass_context
def collection_status(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen collection status")
    state = load_state(root)
    items = []
    for instrument_id in state.get("instruments", {}):
        directory = root / ".treffen" / "collection" / instrument_id
        items.append(
            {
                "instrument_id": instrument_id,
                "built": (directory / "manifest.json").exists(),
                "registered": (directory / "remote.json").exists(),
                "result_packages": len(list((directory / "raw").glob("*"))) if (directory / "raw").exists() else 0,
            }
        )
    emit(
        "treffen collection status",
        {"message": f"{len(items)} collection instruments", "instruments": items},
        human=ctx.obj["human"],
    )


@cli.group()
def synthesis() -> None:
    """Manage traceable findings."""


@synthesis.command("build")
@click.option("--input", "input_path", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.pass_context
def synthesis_build(ctx: click.Context, input_path: Path) -> None:
    """Import candidate findings from JSON while preserving citations."""
    root, _ = load_project(ctx, "treffen synthesis build")
    source = read_json(input_path)
    findings = source.get("findings") if isinstance(source, dict) else source
    if not isinstance(findings, list):
        fail(
            "treffen synthesis build",
            "validation_error",
            "Input must be a findings list or an object containing findings.",
            "Provide structured findings with evidence references.",
            human=ctx.obj["human"],
        )
    allowed = {"consensus", "factual_crux", "values_crux", "theme", "exception", "gap", "action_candidate"}
    for item in findings:
        if not item.get("id") or item.get("kind") not in allowed or not item.get("claim"):
            fail(
                "treffen synthesis build",
                "validation_error",
                "Every finding needs id, supported kind, and claim.",
                "Correct the findings input.",
                human=ctx.obj["human"],
            )
        if item["kind"] != "gap" and not item.get("evidence"):
            fail(
                "treffen synthesis build",
                "evidence_required",
                f"Finding {item['id']} has no evidence.",
                "Add response references; unsupported prose is rejected.",
                human=ctx.obj["human"],
            )
        item.setdefault("counterevidence", [])
        item["review_status"] = "pending"
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    directory = root / ".treffen" / "synthesis" / run_id
    path = directory / "findings.json"
    write_json(path, findings)
    write_json(directory / "review.json", {})
    append_event(root, "synthesis.built", {"run_id": run_id, "findings_hash": digest(findings)})
    emit(
        "treffen synthesis build",
        {
            "message": f"Imported {len(findings)} candidate findings for review.",
            "run_id": run_id,
            "findings": findings,
            "artifacts": [str(path)],
        },
        human=ctx.obj["human"],
    )


def latest_synthesis(root: Path) -> Path | None:
    runs = sorted(path for path in (root / ".treffen" / "synthesis").glob("*") if path.is_dir())
    return runs[-1] if runs else None


@synthesis.command("review")
@click.argument("finding_id")
@click.option("--approve", is_flag=True)
@click.option("--reject", is_flag=True)
@click.pass_context
def synthesis_review(ctx: click.Context, finding_id: str, approve: bool, reject: bool) -> None:
    root, _ = load_project(ctx, "treffen synthesis review")
    run = latest_synthesis(root)
    if not run or approve == reject:
        fail(
            "treffen synthesis review",
            "invalid_review",
            "Select exactly one of --approve or --reject and ensure a synthesis exists.",
            "Build synthesis or correct the review command.",
            human=ctx.obj["human"],
        )
    findings = read_json(run / "findings.json")
    match = next((item for item in findings if item["id"] == finding_id), None)
    if not match:
        fail(
            "treffen synthesis review",
            "finding_missing",
            f"Finding {finding_id} does not exist.",
            "List the current synthesis.",
            human=ctx.obj["human"],
        )
    match["review_status"] = "approved" if approve else "rejected"
    write_json(run / "findings.json", findings)
    append_event(root, "finding.reviewed", {"finding_id": finding_id, "status": match["review_status"]})
    emit(
        "treffen synthesis review",
        {"message": f"Marked {finding_id} {match['review_status']}.", "finding": match},
        human=ctx.obj["human"],
    )


@synthesis.command("list")
@click.pass_context
def synthesis_list(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen synthesis list")
    run = latest_synthesis(root)
    findings = read_json(run / "findings.json", []) if run else []
    emit(
        "treffen synthesis list", {"message": f"{len(findings)} findings", "findings": findings}, human=ctx.obj["human"]
    )


@cli.group()
def design() -> None:
    """Build and approve materials from reviewed findings."""


@design.command("build")
@click.pass_context
def design_build(ctx: click.Context) -> None:
    root, project = load_project(ctx, "treffen design build")
    run = latest_synthesis(root)
    findings = read_json(run / "findings.json", []) if run else []
    approved = [item for item in findings if item.get("review_status") == "approved"]
    if not approved or any(item.get("review_status") == "pending" for item in findings):
        fail(
            "treffen design build",
            "review_incomplete",
            "Design requires approved findings and no pending reviews.",
            "Review every finding first.",
            human=ctx.obj["human"],
        )
    version = datetime.now().strftime("%Y%m%dT%H%M%S")
    directory = root / ".treffen" / "design" / version
    discuss = [item for item in approved if item["kind"] in {"values_crux", "exception", "theme"}]
    asynchronous = [item for item in approved if item["kind"] in {"factual_crux", "gap", "action_candidate"}]
    outcome_text = (load_state(root).get("outcome") or {}).get("text", "")
    agenda = [f"# {project['title']} — Agenda", "", "## Required outcome", "", outcome_text, ""]
    for item in discuss:
        agenda.extend([f"## Discuss: {item['claim']}", "", f"Evidence: {', '.join(item.get('evidence', []))}", ""])
    documents = {
        "agenda.md": agenda,
        "pre-read.md": [f"# {project['title']} — Pre-read", "", *[f"- {item['claim']}" for item in approved]],
        "fixits.md": [
            f"# {project['title']} — Resolve asynchronously",
            "",
            *[f"- {item['claim']}" for item in asynchronous],
        ],
    }
    artifacts = []
    for name, lines in documents.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines).rstrip() + "\n")
        artifacts.append(str(path))
    recommendation = {
        "recommendation": "hold" if discuss else "async",
        "basis": [item["id"] for item in approved],
        "requires_organizer_approval": True,
    }
    recommendation_path = directory / "recommendation.json"
    write_json(recommendation_path, recommendation)
    artifacts.append(str(recommendation_path))
    append_event(root, "design.built", {"version": version, "finding_ids": recommendation["basis"]})
    emit(
        "treffen design build",
        {
            "message": f"Built design {version} for organizer review.",
            "version": version,
            "recommendation": recommendation,
            "artifacts": artifacts,
        },
        human=ctx.obj["human"],
    )


@cli.group()
def simulate() -> None:
    """Rehearse the workflow with EDSL personas instead of Humanize."""


def simulation_config(root: Path) -> dict[str, Any]:
    config = read_json(root / ".treffen" / "simulation" / "personas.json")
    if not config:
        raise SimulationRuntimeError(
            "no personas are configured; run `treffen simulate configure --input <personas.json>`"
        )
    return config


@simulate.command("configure")
@click.option("--input", "input_path", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.pass_context
def simulate_configure(ctx: click.Context, input_path: Path) -> None:
    root, _ = load_project(ctx, "treffen simulate configure")
    config = read_json(input_path)
    if (
        not isinstance(config, dict)
        or not isinstance(config.get("organizer"), dict)
        or not isinstance(config.get("attendees"), list)
    ):
        fail(
            "treffen simulate configure",
            "validation_error",
            "Personas require one organizer object and an attendees list.",
            "See the simulation documentation.",
            human=ctx.obj["human"],
        )
    if not config["organizer"].get("display_name"):
        fail(
            "treffen simulate configure",
            "validation_error",
            "The organizer persona requires display_name.",
            "Name the synthetic organizer.",
            human=ctx.obj["human"],
        )
    state = load_state(root)
    participant_ids = set(state.get("participants", {}))
    attendees = {}
    for persona in config["attendees"]:
        participant_id = persona.get("participant_id")
        if participant_id not in participant_ids or not persona.get("display_name"):
            fail(
                "treffen simulate configure",
                "validation_error",
                f"Persona participant {participant_id!r} is not in the meeting roster.",
                "Add the participant or correct the persona.",
                human=ctx.obj["human"],
            )
        attendees[participant_id] = persona
    missing = participant_ids - set(attendees)
    if missing:
        fail(
            "treffen simulate configure",
            "validation_error",
            f"Missing attendee personas: {', '.join(sorted(missing))}.",
            "Create one persona per participant.",
            human=ctx.obj["human"],
        )
    stored = {"schema_version": "treffen.personas/1.0", "organizer": config["organizer"], "attendees": attendees}
    path = root / ".treffen" / "simulation" / "personas.json"
    write_json(path, stored)
    append_event(root, "simulation.configured", {"persona_hash": digest(stored), "participants": sorted(attendees)})
    emit(
        "treffen simulate configure",
        {
            "message": f"Configured an organizer and {len(attendees)} attendee personas.",
            "personas": stored,
            "artifacts": [str(path)],
        },
        human=ctx.obj["human"],
    )


@simulate.command("survey")
@click.option("--model", required=True)
@click.option("--disable-remote-inference", is_flag=True)
@click.option("--instrument", "instrument_id")
@click.pass_context
def simulate_survey(ctx: click.Context, model: str, disable_remote_inference: bool, instrument_id: str | None) -> None:
    """Have attendee personas take approved instruments directly through EDSL."""
    root, _ = load_project(ctx, "treffen simulate survey")
    if not (root / ".treffen" / "plan" / "approved.json").exists():
        fail(
            "treffen simulate survey",
            "approval_required",
            "The elicitation plan is not approved.",
            "Approve it before model execution.",
            human=ctx.obj["human"],
        )
    state = load_state(root)
    try:
        config = simulation_config(root)
        instruments = state.get("instruments", {})
        selected = (
            {instrument_id: instruments[instrument_id]}
            if instrument_id in instruments
            else instruments
            if instrument_id is None
            else {}
        )
        if not selected:
            raise SimulationRuntimeError("no matching instrument exists")
        normalized = []
        artifacts = []
        for key, instrument in selected.items():
            output = root / ".treffen" / "simulation" / "survey" / f"{key}-results.json.gz"
            normalized.extend(
                run_instrument(
                    instrument, config["attendees"], model, output, disable_remote_inference=disable_remote_inference
                )
            )
            artifacts.append(str(output))
        normalized_path = root / ".treffen" / "simulation" / "survey" / "normalized.json"
        write_json(normalized_path, normalized)
        artifacts.append(str(normalized_path))
    except SimulationRuntimeError as error:
        fail(
            "treffen simulate survey",
            "simulation_error",
            str(error),
            "Install EDSL or correct the personas/instruments.",
            human=ctx.obj["human"],
        )
    append_event(
        root,
        "simulation.survey_completed",
        {"model": model, "responses": len(normalized), "disable_remote_inference": disable_remote_inference},
    )
    emit(
        "treffen simulate survey",
        {
            "message": f"Simulated {len(normalized)} persona-instrument responses.",
            "responses": normalized,
            "artifacts": artifacts,
            "warnings": ["These are synthetic responses and must never be represented as participant evidence."],
        },
        human=ctx.obj["human"],
    )


@simulate.command("synthesize")
@click.option("--model", required=True)
@click.option("--disable-remote-inference", is_flag=True)
@click.pass_context
def simulate_synthesize(ctx: click.Context, model: str, disable_remote_inference: bool) -> None:
    """Ask the organizer persona to turn simulated responses into cited findings."""
    root, _ = load_project(ctx, "treffen simulate synthesize")
    responses = read_json(root / ".treffen" / "simulation" / "survey" / "normalized.json")
    if not responses:
        fail(
            "treffen simulate synthesize",
            "responses_missing",
            "No simulated survey responses exist.",
            "Run `treffen simulate survey` first.",
            human=ctx.obj["human"],
        )
    try:
        config = simulation_config(root)
        prompt = (
            """Analyze the synthetic meeting-prework responses below. Return only a JSON object with a `findings` array. Each finding must have: id, kind (consensus, factual_crux, values_crux, theme, exception, gap, or action_candidate), claim, evidence (response_id strings), and counterevidence. Do not invent evidence.\n\n"""
            + json.dumps(responses, indent=2)
        )
        output = run_prompt(prompt, config["organizer"], model, disable_remote_inference=disable_remote_inference)
        parsed = json.loads(output.removeprefix("```json").removesuffix("```").strip())
    except (json.JSONDecodeError, SimulationRuntimeError) as error:
        fail(
            "treffen simulate synthesize",
            "simulation_error",
            f"Synthesis did not return valid JSON: {error}",
            "Retry or save corrected findings and use `treffen synthesis build`.",
            human=ctx.obj["human"],
        )
    path = root / ".treffen" / "simulation" / "findings.json"
    write_json(path, parsed)
    findings = parsed.get("findings") if isinstance(parsed, dict) else None
    allowed = {"consensus", "factual_crux", "values_crux", "theme", "exception", "gap", "action_candidate"}
    if not isinstance(findings, list) or any(
        not item.get("id")
        or item.get("kind") not in allowed
        or not item.get("claim")
        or (item["kind"] != "gap" and not item.get("evidence"))
        for item in findings
    ):
        fail(
            "treffen simulate synthesize",
            "validation_error",
            "The generated findings violate the evidence contract.",
            "Correct the saved simulation/findings.json and use `treffen synthesis build`.",
            human=ctx.obj["human"],
        )
    for item in findings:
        item.setdefault("counterevidence", [])
        item["review_status"] = "pending"
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    findings_path = root / ".treffen" / "synthesis" / run_id / "findings.json"
    write_json(findings_path, findings)
    write_json(findings_path.parent / "review.json", {})
    append_event(
        root, "simulation.synthesis_completed", {"run_id": run_id, "model": model, "findings_hash": digest(findings)}
    )
    emit(
        "treffen simulate synthesize",
        {
            "message": f"Generated {len(findings)} synthetic findings for organizer review.",
            "run_id": run_id,
            "findings": findings,
            "artifacts": [str(path), str(findings_path)],
            "warnings": ["Synthetic findings are rehearsal data, not participant evidence."],
        },
        human=ctx.obj["human"],
    )


@simulate.command("meeting")
@click.option("--model", required=True)
@click.option("--disable-remote-inference", is_flag=True)
@click.option("--max-turns", type=click.IntRange(min=2), default=12, show_default=True)
@click.pass_context
def simulate_meeting(ctx: click.Context, model: str, disable_remote_inference: bool, max_turns: int) -> None:
    """Simulate attendee discussion and organizer follow-up from an approved agenda."""
    root, project = load_project(ctx, "treffen simulate meeting")
    design_directory = latest_design(root)
    if not design_directory or not (design_directory / "approval.json").exists():
        fail(
            "treffen simulate meeting",
            "approval_required",
            "The meeting design is not approved.",
            "Build, review, and approve the design first.",
            human=ctx.obj["human"],
        )
    try:
        config = simulation_config(root)
        agenda = (design_directory / "agenda.md").read_text()
        state = load_state(root)
        responses = read_json(root / ".treffen" / "simulation" / "survey" / "normalized.json", [])
        synthesis_directory = latest_synthesis(root)
        reviewed_findings = [
            item
            for item in (read_json(synthesis_directory / "findings.json", []) if synthesis_directory else [])
            if item.get("review_status") == "approved"
        ]
        shared_brief = build_shared_brief(state, responses, reviewed_findings)
        brief_path = root / ".treffen" / "simulation" / "meeting" / "shared-pre-meeting-brief.md"
        brief_path.parent.mkdir(parents=True, exist_ok=True)
        brief_path.write_text(shared_brief + "\n")
        decision_owner = (state.get("outcome") or {}).get("decision_owner")
        ordered_attendees = dict(config["attendees"])
        if decision_owner in ordered_attendees:
            ordered_attendees = {
                decision_owner: ordered_attendees[decision_owner],
                **{key: value for key, value in ordered_attendees.items() if key != decision_owner},
            }
        transcript, conversation_results = run_conversation(
            agenda,
            shared_brief,
            config["organizer"],
            ordered_attendees,
            model,
            max_turns=max_turns,
            disable_remote_inference=disable_remote_inference,
        )
        directory = root / ".treffen" / "simulation" / "meeting"
        transcript_path = directory / "transcript.json"
        results_path = directory / "conversation-results.json.gz"
        write_json(transcript_path, transcript)
        save_results(conversation_results, results_path)
        organizer_prompt = f"You are organizing {project['title']}. Based only on the shared pre-meeting brief, approved agenda, and synthetic meeting transcript below, write a follow-up report with sections: Outcome Status, Decision, Rationale, Dissent, Actions (with owners), and Unresolved Questions. Clearly label this as a simulation. The required outcome is: {state.get('outcome', {}).get('text', '')}. Agreement on criteria, process, or next steps is not the required decision. If the transcript does not explicitly reach the required outcome, write `No decision reached` in Decision and explain the blocker under Outcome Status. Do not repair invalid numerical allocations or invent facts.\n\nSHARED BRIEF\n{shared_brief}\n\nAGENDA\n{agenda}\n\nTRANSCRIPT\n{json.dumps(transcript, indent=2)}"
        report = run_prompt(
            organizer_prompt, config["organizer"], model, disable_remote_inference=disable_remote_inference
        )
    except SimulationRuntimeError as error:
        fail(
            "treffen simulate meeting",
            "simulation_error",
            str(error),
            "Check EDSL and model configuration.",
            human=ctx.obj["human"],
        )
    report_path = directory / "follow-up.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(f"# SIMULATION — {project['title']} follow-up\n\n{report.strip()}\n")
    append_event(
        root,
        "simulation.meeting_completed",
        {
            "model": model,
            "participants": list(config["attendees"]),
            "max_turns": max_turns,
            "turns": len(transcript),
            "report_hash": digest(report),
        },
    )
    emit(
        "treffen simulate meeting",
        {
            "message": "Simulated the meeting and wrote a synthetic follow-up report.",
            "transcript": transcript,
            "artifacts": [str(brief_path), str(transcript_path), str(results_path), str(report_path)],
            "warnings": ["The report is synthetic and is not a real decision record."],
        },
        human=ctx.obj["human"],
    )


@simulate.command("transcript")
@click.option("--format", "output_format", type=click.Choice(["html", "json"]), default="html", show_default=True)
@click.option("--output", type=click.Path(dir_okay=False, path_type=Path))
@click.pass_context
def simulate_transcript(ctx: click.Context, output_format: str, output: Path | None) -> None:
    """Export the latest simulated meeting transcript."""
    root, project = load_project(ctx, "treffen simulate transcript")
    source = root / ".treffen" / "simulation" / "meeting" / "transcript.json"
    transcript = read_json(source)
    if not transcript:
        fail(
            "treffen simulate transcript",
            "transcript_missing",
            "No simulated meeting transcript exists.",
            "Run `treffen simulate meeting` first.",
            human=ctx.obj["human"],
        )
    output = output or source.with_suffix(f".{output_format}")
    if not output.is_absolute():
        output = root / output
    if output_format == "html":
        state = load_state(root)
        outcome_text = (state.get("outcome") or {}).get("text", "")
        personas = read_json(root / ".treffen" / "simulation" / "personas.json", {}).get("attendees", {})
        responses = read_json(root / ".treffen" / "simulation" / "survey" / "normalized.json", [])
        prework = []
        for response in responses:
            participant_id = response.get("participant_id")
            participant = state.get("participants", {}).get(participant_id, {})
            persona = personas.get(participant_id, {})
            instrument = state.get("instruments", {}).get(response.get("instrument_id"), {})
            privacy = instrument.get("privacy_policy", "attributed")
            question_map = {item["id"].replace("-", "_"): item for item in instrument.get("questions", [])}
            profile = ", ".join(f"{key.replace('_', ' ')}: {value}" for key, value in persona.get("traits", {}).items())
            prework.append(
                {
                    "display_name": persona.get("display_name") or participant.get("display_name") or participant_id,
                    "role": participant.get("role") or persona.get("traits", {}).get("role"),
                    "instrument_id": instrument.get("id", response.get("instrument_id", "Pre-work")),
                    "memo": (
                        f"You are being asked for pre-work as {participant.get('role') or 'a participant'}. "
                        f"Your response policy is {privacy}. Treffen will use your input to identify shared ground, "
                        "factual gaps, and issues worth live discussion. Synthetic persona brief: "
                        f"{profile or 'no additional traits supplied'}."
                    ),
                    "questions": question_map,
                    "answers": response.get("answers", {}),
                }
            )
        render_transcript_html(
            transcript,
            title=project["title"],
            outcome=outcome_text,
            output=output,
            prework=prework,
        )
    else:
        write_json(output, transcript)
    emit(
        "treffen simulate transcript",
        {
            "message": f"Exported the simulated transcript as {output_format.upper()}.",
            "format": output_format,
            "turns": len(transcript),
            "artifacts": [str(output)],
        },
        human=ctx.obj["human"],
    )


def latest_design(root: Path) -> Path | None:
    versions = sorted(path for path in (root / ".treffen" / "design").glob("*") if path.is_dir())
    return versions[-1] if versions else None


@design.command("approve")
@click.pass_context
def design_approve(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen design approve")
    directory = latest_design(root)
    if not directory:
        fail(
            "treffen design approve",
            "design_missing",
            "No design exists.",
            "Run `treffen design build` first.",
            human=ctx.obj["human"],
        )
    revision = digest(
        {path.name: path.read_text() for path in directory.iterdir() if path.is_file() and path.name != "approval.json"}
    )
    approval = {"status": "approved", "revision": revision, "approved_at": datetime.now().astimezone().isoformat()}
    path = directory / "approval.json"
    write_json(path, approval)
    append_event(root, "design.approved", {"version": directory.name, "revision": revision})
    emit(
        "treffen design approve",
        {"message": "Approved the participant-facing meeting design.", "approval": approval, "artifacts": [str(path)]},
        human=ctx.obj["human"],
    )


@cli.group()
def closeout() -> None:
    """Create the post-meeting decision record."""


@closeout.command("add-notes")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.pass_context
def closeout_add_notes(ctx: click.Context, path: Path) -> None:
    root, _ = load_project(ctx, "treffen closeout add-notes")
    target = root / ".treffen" / "closeout" / "source" / path.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)
    append_event(root, "closeout.notes_added", {"path": str(target)})
    emit(
        "treffen closeout add-notes",
        {"message": "Copied organizer-private meeting notes.", "artifacts": [str(target)]},
        human=ctx.obj["human"],
    )


@closeout.command("build")
@click.pass_context
def closeout_build(ctx: click.Context) -> None:
    root, project = load_project(ctx, "treffen closeout build")
    sources = sorted((root / ".treffen" / "closeout" / "source").glob("*"))
    if not sources:
        fail(
            "treffen closeout build",
            "notes_missing",
            "No meeting notes were added.",
            "Run `treffen closeout add-notes <path>`.",
            human=ctx.obj["human"],
        )
    output = root / ".treffen" / "closeout" / "decision-record.md"
    content = [f"# {project['title']} — Decision record", "", "## Source notes", ""]
    for source in sources:
        content.extend([f"### {source.name}", "", source.read_text(), ""])
    content.extend(
        ["## Decision", "", "Pending organizer completion.", "", "## Actions", "", "Pending organizer completion."]
    )
    output.write_text("\n".join(content).rstrip() + "\n")
    append_event(root, "closeout.built", {"sources": [str(path) for path in sources]})
    emit(
        "treffen closeout build",
        {
            "message": "Built a decision-record draft. Complete it before approval.",
            "artifacts": [str(output)],
            "warnings": ["The CLI does not infer decisions or owners from unstructured notes."],
        },
        human=ctx.obj["human"],
    )


@closeout.command("approve")
@click.pass_context
def closeout_approve(ctx: click.Context) -> None:
    root, _ = load_project(ctx, "treffen closeout approve")
    record = root / ".treffen" / "closeout" / "decision-record.md"
    if not record.exists() or "Pending organizer completion." in record.read_text():
        fail(
            "treffen closeout approve",
            "closeout_incomplete",
            "The decision record still contains pending sections.",
            "Edit the draft to record actual decisions and actions.",
            human=ctx.obj["human"],
        )
    approval = {
        "status": "approved",
        "revision": digest(record.read_text()),
        "approved_at": datetime.now().astimezone().isoformat(),
    }
    path = root / ".treffen" / "closeout" / "approval.json"
    write_json(path, approval)
    append_event(root, "closeout.approved", approval)
    emit(
        "treffen closeout approve",
        {"message": "Approved the close-out record.", "approval": approval, "artifacts": [str(path)]},
        human=ctx.obj["human"],
    )


@cli.command()
@click.pass_context
def version(ctx: click.Context) -> None:
    """Show the installed Treffen version."""
    emit("treffen version", {"version": __version__, "message": __version__}, human=ctx.obj["human"])


def main() -> None:
    cli(obj={})
