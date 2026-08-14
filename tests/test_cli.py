import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from treffen.cli import cli
from treffen.simulation import SimulationRuntimeError, build_shared_brief, render_transcript_html, run_conversation


def test_guide_is_json_by_default():
    result = CliRunner().invoke(cli, ["guide"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["status"] == "ok"
    assert payload["data"]["phases"] == ["consult", "elicit", "synthesize", "design", "close_out"]


def test_human_version():
    result = CliRunner().invoke(cli, ["--human", "version"])

    assert result.exit_code == 0
    assert result.output.strip() == "0.1.0"


def test_agent_next_without_project_gives_setup_action(tmp_path):
    result = CliRunner().invoke(cli, ["-C", str(tmp_path), "agent", "next"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["command"] == "treffen agent next"
    assert payload["data"]["phase"] == "setup"
    assert payload["data"]["action"]["kind"] == "organizer_input"
    assert "treffen init" in payload["data"]["action"]["then"]


def test_init_then_next_enters_consultation(tmp_path):
    meeting = tmp_path / "vendor-selection"
    runner = CliRunner()
    initialized = runner.invoke(
        cli,
        ["init", str(meeting), "--type", "decision", "--title", "Choose a vendor"],
    )
    assert initialized.exit_code == 0

    result = runner.invoke(cli, ["-C", str(meeting), "next"])
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["data"]["phase"] == "consult"
    assert payload["data"]["project"]["meeting_type"] == "decision"
    assert (meeting / ".treffen" / "project.json").is_file()


def test_project_discovery_walks_upward(tmp_path):
    meeting = tmp_path / "meeting"
    runner = CliRunner()
    runner.invoke(cli, ["init", str(meeting), "--type", "retro", "--title", "Quarterly retro"])
    nested = meeting / "notes" / "drafts"
    nested.mkdir(parents=True)

    result = runner.invoke(cli, ["-C", str(nested), "agent", "next"])
    payload = json.loads(result.output)
    assert payload["data"]["phase"] == "consult"
    assert payload["data"]["project"]["title"] == "Quarterly retro"


def test_init_rejects_invalid_datetime(tmp_path):
    result = CliRunner().invoke(
        cli,
        ["init", str(tmp_path / "meeting"), "--type", "status", "--title", "Status", "--scheduled-at", "tomorrowish"],
    )

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["errors"][0]["code"] == "invalid_datetime"


def test_vendor_bundle_reaches_safe_external_boundary(tmp_path, monkeypatch):
    runner = CliRunner()
    repository = Path(__file__).parents[1]
    meeting = tmp_path / "vendor-decision"

    initialized = runner.invoke(
        cli,
        ["init", str(meeting), "--input", str(repository / "examples/vendor-decision/meeting.json")],
    )
    assert initialized.exit_code == 0, initialized.output

    proposed = runner.invoke(cli, ["-C", str(meeting), "plan", "propose"])
    assert proposed.exit_code == 0, proposed.output
    approved = runner.invoke(cli, ["-C", str(meeting), "plan", "approve"])
    assert approved.exit_code == 0, approved.output

    applied = runner.invoke(
        cli,
        ["-C", str(meeting), "apply", "--input", str(repository / "examples/vendor-decision/instruments.json")],
    )
    assert applied.exit_code == 0, applied.output
    built = runner.invoke(cli, ["-C", str(meeting), "collection", "build"])
    assert built.exit_code == 0, built.output

    result = runner.invoke(cli, ["-C", str(meeting), "agent", "next"])
    payload = json.loads(result.output)
    assert payload["data"]["action"]["kind"] == "execution_choice"
    assert payload["data"]["action"]["requires_approval"] is True
    assert (meeting / ".treffen/collection/decision-core/manifest.json").is_file()
    assert (meeting / ".treffen/collection/migration-interview/survey.ep").is_file()
    assert (meeting / ".treffen/collection/migration-interview/agent_list.ep").is_file()
    assert (meeting / ".treffen/collection/migration-interview/jobs.ep").is_file()

    from edsl import AgentList, Jobs, Survey

    directory = meeting / ".treffen/collection/decision-core"
    assert len(Survey.git.load(directory / "survey.ep").questions) == 7
    assert len(AgentList.git.load(directory / "agent_list.ep")) == 2
    assert isinstance(Jobs.git.load(directory / "jobs.ep"), Jobs)
    schema = json.loads((directory / "humanize-schema.json").read_text())
    assert set(schema) == {"questions"}
    assert schema["questions"]["option_ranking"]["optional"] is False

    refused = runner.invoke(cli, ["-C", str(meeting), "collection", "deploy", "decision-core"])
    assert json.loads(refused.output)["errors"][0]["code"] == "approval_required"
    monkeypatch.setattr(
        "treffen.cli.run_ep",
        lambda command: {"status": "ok", "data": {"human_survey_uuid": "survey-123", "command": command}},
    )
    deployed = runner.invoke(
        cli, ["-C", str(meeting), "collection", "deploy", "decision-core", "--approve"]
    )
    assert deployed.exit_code == 0, deployed.output
    remote = json.loads((directory / "remote.json").read_text())
    assert remote["human_survey_uuid"] == "survey-123"
    command = remote["create_response"]["data"]["command"]
    assert "--schema" in command
    assert "--agent_list" not in command


def test_dry_run_init_writes_nothing(tmp_path):
    runner = CliRunner()
    repository = Path(__file__).parents[1]
    meeting = tmp_path / "meeting"
    result = runner.invoke(
        cli,
        [
            "init",
            str(meeting),
            "--input",
            str(repository / "examples/vendor-decision/meeting.json"),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    assert not meeting.exists()


def test_consultation_granular_commands_enable_plan(tmp_path):
    runner = CliRunner()
    meeting = tmp_path / "retro"
    assert runner.invoke(cli, ["init", str(meeting), "--type", "retro", "--title", "Team retro"]).exit_code == 0
    assert runner.invoke(cli, ["-C", str(meeting), "participant", "add", "sam", "--name", "Sam"]).exit_code == 0
    assert runner.invoke(cli, ["-C", str(meeting), "outcome", "set", "--text", "Choose one experiment"]).exit_code == 0
    assert (
        runner.invoke(
            cli, ["-C", str(meeting), "context", "add", "--kind", "history", "--text", "First retro"]
        ).exit_code
        == 0
    )

    result = runner.invoke(cli, ["-C", str(meeting), "next"])
    payload = json.loads(result.output)
    assert payload["data"]["action"]["commands"] == ["treffen plan propose"]


def test_invalid_instrument_bundle_is_atomic(tmp_path):
    runner = CliRunner()
    meeting = tmp_path / "meeting"
    runner.invoke(cli, ["init", str(meeting), "--type", "decision", "--title", "Decision"])
    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps(
            {
                "schema_version": "treffen.instrument-bundle/1.0",
                "instruments": [
                    {
                        "id": "survey",
                        "participants": ["missing"],
                        "privacy_policy": "attributed",
                        "questions": [{"id": "q1", "type": "free_text", "text": "Why?"}],
                    }
                ],
            }
        )
    )

    result = runner.invoke(cli, ["-C", str(meeting), "apply", "--input", str(bad)])
    assert result.exit_code == 1
    state = json.loads((meeting / ".treffen/cache/state.json").read_text())
    assert state["instruments"] == {}


def test_findings_design_and_closeout_gates(tmp_path):
    runner = CliRunner()
    meeting = tmp_path / "meeting"
    runner.invoke(cli, ["init", str(meeting), "--type", "decision", "--title", "Choose"])
    runner.invoke(cli, ["-C", str(meeting), "participant", "add", "sam", "--name", "Sam"])
    runner.invoke(cli, ["-C", str(meeting), "outcome", "set", "--text", "Choose A or B"])
    runner.invoke(cli, ["-C", str(meeting), "context", "add", "--kind", "fact", "--text", "Two options"])
    runner.invoke(cli, ["-C", str(meeting), "plan", "propose"])
    runner.invoke(cli, ["-C", str(meeting), "plan", "approve"])

    findings_path = tmp_path / "findings.json"
    findings_path.write_text(
        json.dumps(
            {
                "findings": [
                    {
                        "id": "crux-1",
                        "kind": "values_crux",
                        "claim": "Speed and control are weighted differently.",
                        "evidence": ["decision-core/response-1", "decision-core/response-2"],
                    }
                ]
            }
        )
    )
    built = runner.invoke(cli, ["-C", str(meeting), "synthesis", "build", "--input", str(findings_path)])
    assert built.exit_code == 0, built.output
    premature = runner.invoke(cli, ["-C", str(meeting), "design", "build"])
    assert premature.exit_code == 1
    assert runner.invoke(cli, ["-C", str(meeting), "synthesis", "review", "crux-1", "--approve"]).exit_code == 0
    assert runner.invoke(cli, ["-C", str(meeting), "design", "build"]).exit_code == 0
    assert runner.invoke(cli, ["-C", str(meeting), "design", "approve"]).exit_code == 0

    notes = tmp_path / "notes.md"
    notes.write_text("We chose A. Sam owns migration.")
    runner.invoke(cli, ["-C", str(meeting), "closeout", "add-notes", str(notes)])
    runner.invoke(cli, ["-C", str(meeting), "closeout", "build"])
    incomplete = runner.invoke(cli, ["-C", str(meeting), "closeout", "approve"])
    assert incomplete.exit_code == 1
    assert json.loads(incomplete.output)["errors"][0]["code"] == "closeout_incomplete"


def test_simulated_persona_workflow(tmp_path, monkeypatch):
    runner = CliRunner()
    repository = Path(__file__).parents[1]
    meeting = tmp_path / "vendor"
    runner.invoke(cli, ["init", str(meeting), "--input", str(repository / "examples/vendor-decision/meeting.json")])
    runner.invoke(cli, ["-C", str(meeting), "plan", "propose"])
    runner.invoke(cli, ["-C", str(meeting), "plan", "approve"])
    runner.invoke(
        cli, ["-C", str(meeting), "apply", "--input", str(repository / "examples/vendor-decision/instruments.json")]
    )

    personas = {
        "organizer": {"display_name": "Olivia", "traits": {"role": "facilitator"}},
        "attendees": [
            {
                "participant_id": participant_id,
                "display_name": participant_id.title(),
                "traits": {"preference": "pragmatic"},
            }
            for participant_id in ("priya", "alice", "chen", "marco")
        ],
    }
    persona_path = tmp_path / "personas.json"
    persona_path.write_text(json.dumps(personas))
    configured = runner.invoke(cli, ["-C", str(meeting), "simulate", "configure", "--input", str(persona_path)])
    assert configured.exit_code == 0, configured.output

    def fake_instrument(instrument, personas_by_id, model, output, *, disable_remote_inference):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("synthetic EDSL results")
        return [
            {
                "response_id": f"{instrument['id']}/{participant_id}",
                "instrument_id": instrument["id"],
                "participant_id": participant_id,
                "answers": {"position": "Prefer speed"},
            }
            for participant_id in instrument["participants"]
        ]

    prompts = iter(
        [
            json.dumps(
                {
                    "findings": [
                        {
                            "id": "values-1",
                            "kind": "values_crux",
                            "claim": "Speed and control have different weights.",
                            "evidence": ["decision-core/priya", "decision-core/marco"],
                            "counterevidence": [],
                        }
                    ]
                }
            ),
            "## Decision\nChoose the rehearsed option.\n\n## Actions\nPriya owns validation.",
        ]
    )

    class FakeConversationResults:
        def to_dict(self):
            return {"data": [{"answer": {"dialogue": "synthetic"}}]}

    def fake_conversation(*args, **kwargs):
        return (
            [{"Olivia": "What tradeoff matters most?"}, {"Priya": "Speed matters most."}],
            FakeConversationResults(),
        )

    monkeypatch.setattr("treffen.cli.run_instrument", fake_instrument)
    monkeypatch.setattr("treffen.cli.run_prompt", lambda *args, **kwargs: next(prompts))
    monkeypatch.setattr("treffen.cli.run_conversation", fake_conversation)

    surveyed = runner.invoke(cli, ["-C", str(meeting), "simulate", "survey", "--model", "test-model"])
    assert surveyed.exit_code == 0, surveyed.output
    synthesized = runner.invoke(cli, ["-C", str(meeting), "simulate", "synthesize", "--model", "test-model"])
    assert synthesized.exit_code == 0, synthesized.output
    runner.invoke(cli, ["-C", str(meeting), "synthesis", "review", "values-1", "--approve"])
    runner.invoke(cli, ["-C", str(meeting), "design", "build"])
    runner.invoke(cli, ["-C", str(meeting), "design", "approve"])
    simulated = runner.invoke(cli, ["-C", str(meeting), "simulate", "meeting", "--model", "test-model"])
    assert simulated.exit_code == 0, simulated.output
    report = meeting / ".treffen/simulation/meeting/follow-up.md"
    assert report.is_file()
    assert report.read_text().startswith("# SIMULATION")
    transcript = json.loads((meeting / ".treffen/simulation/meeting/transcript.json").read_text())
    assert transcript[1] == {"Priya": "Speed matters most."}


def test_conversation_simulation_rejects_offline_flag_explicitly():
    with pytest.raises(SimulationRuntimeError, match="cannot honor --disable-remote-inference"):
        run_conversation(
            "# Agenda",
            "# Shared brief",
            {"display_name": "Organizer"},
            {"sam": {"display_name": "Sam"}},
            "test-model",
            max_turns=4,
            disable_remote_inference=True,
        )


def test_transcript_html_escapes_content(tmp_path):
    output = tmp_path / "transcript.html"
    render_transcript_html(
        [{"Sam <Lead>": "I prefer A & B."}],
        title="Choose <vendor>",
        outcome="Pick A & B",
        output=output,
        prework=[
            {
                "display_name": "Sam <Lead>",
                "role": "Engineering",
                "instrument_id": "survey",
                "memo": "Answer honestly & briefly.",
                "questions": {"choice": {"text": "Pick <one>", "type": "free_text"}},
                "answers": {"choice": "A & B"},
            }
        ],
    )
    rendered = output.read_text()
    assert "Sam &lt;Lead&gt;" in rendered
    assert "Choose &lt;vendor&gt;" in rendered
    assert "I prefer A &amp; B." in rendered
    assert "Pre-meeting packets" in rendered
    assert "Answer honestly &amp; briefly." in rendered
    assert "Pick &lt;one&gt;" in rendered
    assert "E[🦜] Expected Parrot" in rendered
    assert "--ep-green:#428a5f" in rendered


def test_shared_brief_aggregates_without_raw_qualitative_answers():
    state = {
        "outcome": {"text": "Choose A or B"},
        "instruments": {
            "decision": {
                "participants": ["a", "b"],
                "privacy_policy": "attributed",
                "questions": [
                    {"id": "score", "type": "linear_scale", "text": "Confidence?"},
                    {"id": "why", "type": "free_text", "text": "Why?"},
                ],
            }
        },
    }
    responses = [
        {"instrument_id": "decision", "answers": {"score": 4, "why": "secret A"}},
        {"instrument_id": "decision", "answers": {"score": 8, "why": "secret B"}},
    ]
    brief = build_shared_brief(state, responses, [{"claim": "Reviewed claim"}])
    assert "mean 6; range 4–8" in brief
    assert "2 qualitative response(s)" in brief
    assert "secret A" not in brief
