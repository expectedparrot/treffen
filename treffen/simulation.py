"""Optional EDSL execution boundary for synthetic meeting rehearsals."""

from __future__ import annotations

import gzip
import html
import json
import re
from pathlib import Path
from typing import Any


class SimulationRuntimeError(RuntimeError):
    """The optional EDSL runtime is unavailable or returned unusable output."""


def save_results(results: Any, output: Path) -> None:
    """Persist full-fidelity EDSL Results using the current serialization API."""
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        payload = results.to_dict()
    except AttributeError:
        # Conversation.to_results() currently creates Results without a Survey,
        # which recent EDSL serializers cannot encode as a complete Results object.
        payload = {"edsl_class_name": "ConversationResults", "data": [item.to_dict() for item in results]}
    serialized = json.dumps(payload, separators=(",", ":")).encode()
    if output.suffix == ".gz":
        output.write_bytes(gzip.compress(serialized))
    else:
        output.write_bytes(serialized)


def _answer_html(answer: Any) -> str:
    if isinstance(answer, list) and answer and all(isinstance(item, dict) and "role" in item for item in answer):
        exchanges = []
        for item in answer:
            content = " ".join(str(part.get("text", "")) for part in item.get("content", []) if isinstance(part, dict))
            exchanges.append(
                f'<div class="exchange {html.escape(str(item["role"]))}"><strong>{html.escape(str(item["role"]).title())}</strong><p>{html.escape(content)}</p></div>'
            )
        return f'<div class="interview">{"".join(exchanges)}</div>'
    if isinstance(answer, (dict, list)):
        return f"<pre>{html.escape(json.dumps(answer, indent=2))}</pre>"
    return f"<p>{html.escape(str(answer))}</p>"


def render_transcript_html(
    transcript: list[dict[str, str]],
    *,
    title: str,
    outcome: str,
    output: Path,
    prework: list[dict[str, Any]] | None = None,
) -> None:
    """Render a self-contained, accessible, print-friendly transcript."""
    speakers = list(dict.fromkeys(speaker for turn in transcript for speaker in turn))
    palette = ["#428a5f", "#8b4a2d", "#3f6f8f", "#76527d", "#69752c", "#a06050"]
    colors = {speaker: palette[index % len(palette)] for index, speaker in enumerate(speakers)}
    cards = []
    for index, turn in enumerate(transcript, start=1):
        speaker, statement = next(iter(turn.items()))
        initials = "".join(part[0] for part in speaker.split()[:2]).upper()
        paragraphs = "".join(
            f"<p>{html.escape(paragraph).replace(chr(10), '<br>')}</p>"
            for paragraph in statement.strip().split("\n\n")
            if paragraph.strip()
        )
        cards.append(
            f'<article class="turn" style="--speaker:{colors[speaker]}"><div class="avatar">{html.escape(initials)}</div>'
            f'<div class="content"><header><strong>{html.escape(speaker)}</strong><span>Turn {index}</span></header>'
            f"{paragraphs}</div></article>"
        )
    legend = "".join(
        f'<li><span style="background:{colors[speaker]}"></span>{html.escape(speaker)}</li>' for speaker in speakers
    )
    packets = []
    for packet in prework or []:
        answers = []
        questions = packet.get("questions", {})
        for question_id, answer in packet.get("answers", {}).items():
            question = questions.get(question_id, {})
            answers.append(
                f'<section class="answer"><h4>{html.escape(question.get("text", question_id))}</h4>'
                f'<div class="answer-meta">{html.escape(question.get("type", "response").replace("_", " ").title())}</div>'
                f"{_answer_html(answer)}</section>"
            )
        packets.append(
            f'<details class="packet"><summary><span class="packet-name">{html.escape(packet["display_name"])}</span>'
            f"<span>{html.escape(packet.get('role') or 'Participant')} · {html.escape(packet.get('instrument_id', 'Pre-work'))}</span></summary>"
            f'<div class="packet-body"><section class="memo"><h4>Pre-meeting memo</h4><p><strong>Meeting:</strong> {html.escape(title)}</p>'
            f"<p><strong>Required outcome:</strong> {html.escape(outcome)}</p><p>{html.escape(packet.get('memo', 'Your input will identify agreement, factual gaps, and issues requiring live discussion.'))}</p></section>"
            f"<section><h4>Submitted answers</h4>{''.join(answers)}</section></div></details>"
        )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Simulation transcript — {html.escape(title)}</title><style>
:root {{ color-scheme:light;--ep-green:#428a5f;--ep-green-light:#5ba97a;--ep-green-soft:rgba(66,138,95,.10);--ink:#1a1a1a;--muted:#666;--paper:#fff;--wash:#f5f5f5;--border:#e0e0e0;--serif:Georgia,"Times New Roman",serif;--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;--mono:"SF Mono",Consolas,"Liberation Mono",Menlo,monospace }}
* {{ box-sizing:border-box }} html {{ -webkit-font-smoothing:antialiased }} body {{ margin:0;background:white;color:var(--ink);font:16px/1.6 var(--sans) }}
.masthead {{ padding:22px 24px 18px;background:white;border-bottom:3px solid var(--ep-green) }} .masthead>div,main {{ width:min(960px,calc(100% - 40px));margin:auto }}
.topline {{ display:flex;align-items:baseline;justify-content:space-between;gap:1rem }} .eyebrow {{ margin:0;color:var(--ep-green);font:600 .9rem var(--serif) }} .brand {{ color:var(--ep-green);font:.9rem var(--serif) }}
h1 {{ max-width:760px;margin:16px 0 0;font:600 clamp(1.8rem,5vw,2.7rem)/1.12 var(--serif) }} .outcome {{ max-width:760px;margin:12px 0 0;color:var(--muted);font-size:.98rem }}
main {{ padding:20px 0 64px }} .summary {{ display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0;background:white }} .stat {{ padding:11px 13px;border:1px solid var(--border);border-radius:6px;background:var(--wash) }}
.stat small,.participants>small {{ display:block;color:var(--muted);font-size:.72rem;font-weight:700;text-transform:uppercase }} .stat strong {{ display:block;margin-top:2px;color:var(--ep-green);font-size:1.2rem }}
.participants {{ grid-column:1/-1;padding:10px 12px;border:1px solid var(--border);border-radius:6px }} ul {{ display:flex;flex-wrap:wrap;gap:6px 18px;margin:7px 0 0;padding:0;list-style:none }} li {{ color:var(--muted);font-size:.84rem }} li span {{ display:inline-block;width:8px;height:8px;margin-right:6px;border-radius:50% }}
.notice {{ margin:20px 0;padding:11px 14px;border-left:3px solid var(--ep-green);border-radius:0 4px 4px 0;background:var(--ep-green-soft);color:#315f43;font-size:.86rem }}
.prework {{ margin:28px 0 38px }} .section-head {{ margin:26px 0 10px;border-bottom:1px solid var(--border);padding-bottom:5px }} .section-head h2 {{ margin:0;color:var(--ep-green);font:600 1.2rem var(--serif) }} .section-head p {{ margin:3px 0 0;color:var(--muted);font-size:.88rem }}
.packet {{ margin:8px 0;border:1px solid var(--border);border-radius:6px;background:white;overflow:hidden }} .packet summary {{ display:flex;justify-content:space-between;gap:16px;padding:12px 14px;cursor:pointer;color:var(--muted);font-size:.82rem }} .packet summary:hover {{ background:var(--wash) }} .packet-name {{ color:var(--ink);font-size:.95rem;font-weight:700 }}
.packet-body {{ padding:1px 16px 18px;border-top:1px solid var(--border) }} .memo {{ margin:14px 0;padding:12px 14px;border-radius:4px;background:var(--wash);border-left:3px solid var(--ep-green) }} .packet h4 {{ margin:16px 0 5px;font:600 .98rem var(--serif) }} .memo p {{ margin:4px 0 }}
.answer {{ padding:8px 0 13px;border-bottom:1px solid var(--border) }} .answer:last-child {{ border-bottom:0 }} .answer h4 {{ margin-bottom:1px }} .answer-meta {{ margin-bottom:6px;color:var(--ep-green);font:700 .68rem var(--mono);text-transform:uppercase }} .answer p {{ margin:4px 0 }}
.answer pre {{ overflow:auto;padding:10px;border-radius:4px;background:var(--wash);font:12px/1.5 var(--mono);white-space:pre-wrap }} .interview {{ margin-top:8px }} .exchange {{ margin:7px 0;padding:9px 11px;border-radius:4px;background:var(--wash) }} .exchange.respondent {{ margin-left:20px;background:var(--ep-green-soft) }} .exchange strong {{ color:var(--ep-green);font:700 .68rem var(--mono);text-transform:uppercase }}
.turn {{ display:grid;grid-template-columns:42px 1fr;gap:12px;margin:12px 0 }} .avatar {{ display:grid;width:38px;height:38px;place-items:center;border-radius:50%;background:var(--speaker);color:white;font-size:.72rem;font-weight:800 }}
.content {{ overflow:hidden;padding:13px 16px;border:1px solid var(--border);border-left:3px solid var(--speaker);border-radius:0 5px 5px 0;background:white }} .content header {{ display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:6px }} .content header strong {{ color:var(--speaker);font-size:.96rem }} .content header span {{ color:var(--muted);font:700 .68rem var(--mono);text-transform:uppercase }}
.content p {{ margin:0 0 9px }} .content p:last-child {{ margin-bottom:0 }} footer {{ margin-top:34px;padding-top:12px;border-top:1px solid var(--border);color:var(--muted);font-size:.78rem;text-align:center }}
@media(max-width:600px) {{ main {{ width:min(100% - 24px,860px) }} .summary {{ grid-template-columns:1fr }} .participants {{ grid-column:auto }} .turn {{ grid-template-columns:36px 1fr;gap:9px }} .avatar {{ width:36px;height:36px }} .content {{ padding:15px }} }}
@media print {{ .masthead {{ padding:18px 0 }} main {{ width:100% }} .turn {{ break-inside:avoid }} }}
</style></head><body><header class="masthead"><div><div class="topline"><p class="eyebrow">Treffen · Synthetic rehearsal</p><span class="brand">E[🦜] Expected Parrot</span></div><h1>{html.escape(title)}</h1><p class="outcome"><strong>Required outcome:</strong> {html.escape(outcome)}</p></div></header>
<main><section class="summary"><div class="stat"><small>Conversation</small><strong>{len(transcript)} turns</strong></div><div class="stat"><small>Participants</small><strong>{len(speakers)} personas</strong></div><div class="participants"><small>Speakers</small><ul>{legend}</ul></div></section>
<aside class="notice"><strong>Simulation:</strong> This transcript was generated by synthetic personas. It is not a record of a real meeting or participant evidence.</aside>
<section class="prework"><div class="section-head"><h2>Pre-meeting packets</h2><p>The memo and complete response submitted by each synthetic participant.</p></div>{"".join(packets) if packets else "<p>No pre-work responses were recorded.</p>"}</section>
<div class="section-head"><h2>Meeting transcript</h2><p>The conversation generated from the approved agenda.</p></div><section>{"".join(cards)}</section><footer>Generated by Treffen · Expected Parrot</footer></main></body></html>"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document)


def question_name(identifier: str) -> str:
    value = re.sub(r"\W+", "_", identifier).strip("_")
    return f"q_{value}" if value and value[0].isdigit() else value


def build_question(specification: dict[str, Any]) -> Any:
    try:
        from edsl import (
            QuestionBudget,
            QuestionCheckBox,
            QuestionCheckBoxWithOther,
            QuestionCompute,
            QuestionFileUpload,
            QuestionFreeText,
            QuestionInterview,
            QuestionLinearScale,
            QuestionList,
            QuestionMatrix,
            QuestionMultipleChoice,
            QuestionMultipleChoiceWithOther,
            QuestionNumerical,
            QuestionRank,
            QuestionTopK,
            QuestionYesNo,
        )
    except ImportError as error:
        raise SimulationRuntimeError("EDSL is not installed; install Treffen with the fielding extra") from error

    common = {"question_name": question_name(specification["id"]), "question_text": specification["text"]}
    kind = specification["type"]
    if kind == "yes_no":
        return QuestionYesNo(**common)
    if kind in {"multiple_choice", "likert_five"}:
        options = specification.get("options") or [
            "Strongly disagree",
            "Disagree",
            "Neutral",
            "Agree",
            "Strongly agree",
        ]
        return QuestionMultipleChoice(**common, question_options=options, use_code=False)
    if kind == "multiple_choice_with_other":
        return QuestionMultipleChoiceWithOther(
            **common,
            question_options=specification["options"],
            other_option_text=specification.get("other_option_text", "Other"),
        )
    if kind == "checkbox":
        return QuestionCheckBox(
            **common,
            question_options=specification["options"],
            min_selections=specification.get("min_selections"),
            max_selections=specification.get("max_selections"),
        )
    if kind == "checkbox_with_other":
        return QuestionCheckBoxWithOther(
            **common,
            question_options=specification["options"],
            min_selections=specification.get("min_selections"),
            max_selections=specification.get("max_selections"),
            other_option_text=specification.get("other_option_text", "Other"),
        )
    if kind == "top_k":
        selections = specification.get("num_selections") or specification.get("max_selections")
        if selections is None:
            raise SimulationRuntimeError("top_k questions require num_selections or max_selections")
        return QuestionTopK(
            **common,
            question_options=specification["options"],
            min_selections=selections,
            max_selections=selections,
            use_code=False,
        )
    if kind == "rank":
        return QuestionRank(
            **common,
            question_options=specification["options"],
            num_selections=specification.get("num_selections"),
            use_code=False,
        )
    if kind == "budget":
        return QuestionBudget(
            **common, question_options=specification["options"], budget_sum=specification["budget_sum"]
        )
    if kind == "linear_scale":
        labels = {int(key): value for key, value in specification.get("option_labels", {}).items()}
        return QuestionLinearScale(**common, question_options=specification["options"], option_labels=labels)
    if kind == "numerical":
        return QuestionNumerical(
            **common,
            min_value=specification.get("min_value"),
            max_value=specification.get("max_value"),
        )
    if kind == "matrix":
        return QuestionMatrix(
            **common,
            question_items=specification["items"],
            question_options=specification["options"],
            option_labels=specification.get("option_labels"),
        )
    if kind == "list":
        return QuestionList(
            **common,
            min_list_items=specification.get("min_selections"),
            max_list_items=specification.get("max_selections"),
        )
    if kind == "file_upload":
        return QuestionFileUpload(**common)
    if kind == "compute":
        return QuestionCompute(**common)
    if kind == "interview":
        return QuestionInterview(
            **common, interview_guide=specification["interview_guide"], max_turns=specification["max_turns"]
        )
    if kind == "free_text":
        return QuestionFreeText(**common)
    raise SimulationRuntimeError(f"unsupported EDSL question type: {kind}")


def edsl_objects(
    instrument: dict[str, Any], personas: dict[str, dict[str, Any]], model_name: str
) -> tuple[Any, Any, Any]:
    try:
        from edsl import Agent, AgentList, Model, Survey
    except ImportError as error:
        raise SimulationRuntimeError("EDSL is not installed; install Treffen with the fielding extra") from error
    questions = [build_question(item) for item in instrument["questions"]]
    agents = []
    for participant_id in instrument["participants"]:
        persona = personas.get(participant_id)
        if persona is None:
            raise SimulationRuntimeError(f"no persona exists for participant {participant_id}")
        traits = {**persona.get("traits", {}), "participant_id": participant_id, "meeting_role": persona.get("role")}
        arguments = {"name": persona["display_name"], "traits": traits}
        if persona.get("instructions"):
            arguments["instruction"] = persona["instructions"]
        agents.append(Agent(**arguments))
    return Survey(questions), AgentList(agents), Model(model_name)


def run_instrument(
    instrument: dict[str, Any],
    personas: dict[str, dict[str, Any]],
    model_name: str,
    output: Path,
    *,
    disable_remote_inference: bool,
) -> list[dict[str, Any]]:
    survey, agents, model = edsl_objects(instrument, personas, model_name)
    results = survey.by(agents).by(model).run(disable_remote_inference=disable_remote_inference)
    save_results(results, output)
    rows = []
    for index, result in enumerate(results.to_dict(add_edsl_version=False)["data"], start=1):
        agent = result["agent"]
        participant_id = agent.get("traits", {}).get("participant_id")
        rows.append(
            {
                "response_id": f"{instrument['id']}/sim-{index}",
                "instrument_id": instrument["id"],
                "participant_id": participant_id,
                "persona_name": agent.get("name"),
                "answers": result["answer"],
            }
        )
    return rows


def run_prompt(prompt: str, persona: dict[str, Any], model_name: str, *, disable_remote_inference: bool) -> str:
    try:
        from edsl import Agent, Model, QuestionFreeText
    except ImportError as error:
        raise SimulationRuntimeError("EDSL is not installed; install Treffen with the fielding extra") from error
    arguments = {"name": persona["display_name"], "traits": persona.get("traits", {})}
    if persona.get("instructions"):
        arguments["instruction"] = persona["instructions"]
    agent = Agent(**arguments)
    result = (
        QuestionFreeText(question_name="simulation_output", question_text=prompt)
        .by(agent)
        .by(Model(model_name))
        .run(disable_remote_inference=disable_remote_inference)
    )
    return str(result.select("answer.simulation_output").first())


def run_conversation(
    agenda: str,
    shared_brief: str,
    organizer: dict[str, Any],
    attendees: dict[str, dict[str, Any]],
    model_name: str,
    *,
    max_turns: int,
    disable_remote_inference: bool,
) -> tuple[list[dict[str, str]], Any]:
    """Run an agenda-grounded multi-party conversation with the organizer as focal speaker."""
    if disable_remote_inference:
        raise SimulationRuntimeError(
            "the Conversation package currently runs through Coop and cannot honor --disable-remote-inference"
        )
    try:
        from conversation import Conversation
        from conversation.next_speaker_utilities import turn_taking_generator_with_focal_speaker
        from edsl import Agent, AgentList, Model, QuestionFreeText
    except ImportError as error:
        raise SimulationRuntimeError(
            "the Conversation package is not installed; install Treffen with the simulation extra"
        ) from error

    def make_agent(persona: dict[str, Any], participant_id: str | None = None) -> Any:
        traits = {**persona.get("traits", {})}
        if participant_id:
            traits["participant_id"] = participant_id
        arguments = {"name": persona["display_name"], "traits": traits}
        if persona.get("instructions"):
            arguments["instruction"] = persona["instructions"]
        return Agent(**arguments)

    organizer_agent = make_agent(organizer)
    agents = AgentList([organizer_agent, *[make_agent(persona, key) for key, persona in attendees.items()]])
    speaking_order = ", then ".join(persona["display_name"] for persona in attendees.values())

    def focal_turn_taking(agent_list: Any, speakers_so_far: list[Any], **_: Any) -> Any:
        return turn_taking_generator_with_focal_speaker(
            agent_list=agent_list,
            speakers_so_far=speakers_so_far,
            focal_speaker_index=0,
        )

    safe_shared_brief = shared_brief.replace("{{", "[").replace("}}", "]")
    question = QuestionFreeText(
        question_name="dialogue",
        question_text=(
            "You are {{ speaker_name }} in a simulated decision meeting. Speak like a real person in a live meeting, not "
            "like a report, consultant, or chatbot. Use one short conversational turn: normally 1–3 sentences and no more "
            "than 55 words. Make one useful point, objection, answer, or proposal. Do not summarize the discussion, praise "
            "other speakers, list several considerations, repeat the agenda, or end with a generic invitation for others "
            "to speak. It is fine to be tentative, blunt, incomplete, or briefly disagree. Refer to another person only "
            "when directly answering or challenging them.\n\n"
            "The organizer alone facilitates: ask one specific question, resolve one ambiguity, test for dissent, or call "
            "the decision. Attendees never facilitate and should answer from their persona and expertise. Do not invent "
            "vendor facts absent from the agenda or conversation. If allocating points, the complete allocation must total "
            "exactly 100. Agreement about process or criteria is not the required decision. Never attribute a response, "
            "estimate, or preference to anyone other than the person named in the shared brief.\n\n"
            f"FLOOR ORDER\nThe organizer alternates with attendees in this order: {speaking_order}. When the organizer "
            "asks a direct question, address the attendee who is scheduled to speak next.\n\n"
            f"SHARED PRE-MEETING BRIEF (everyone received and read this before the meeting)\n{safe_shared_brief}\n\n"
            f"APPROVED AGENDA\n{agenda}\n\n"
            "CONVERSATION SO FAR\n{{ conversation }}\n\n{{ round_message }}\nWhat do you say next?"
        ),
    )
    conversation = Conversation(
        agent_list=agents,
        max_turns=max_turns,
        next_statement_question=question,
        next_speaker_generator=focal_turn_taking,
        per_round_message_template=(
            "Turn {{ current_turn + 1 }} of {{ max_turns }}. "
            "{% if current_turn >= max_turns - 2 %}This is a closing turn: explicitly test whether the required outcome "
            "has been reached; if not, state the blocker or smallest next action. Stay under 55 words.{% else %}Make one "
            "specific contribution that moves toward the required outcome. Stay under 55 words.{% endif %}"
        ),
        default_model=Model(model_name),
    )
    conversation.converse()
    return conversation.agent_statements.transcript, conversation.to_results()


def build_shared_brief(
    state: dict[str, Any], responses: list[dict[str, Any]], reviewed_findings: list[dict[str, Any]]
) -> str:
    """Build deterministic, participant-safe statistics for simulated attendees."""
    lines = ["# Shared pre-meeting brief", "", f"Required outcome: {(state.get('outcome') or {}).get('text', '')}", ""]
    lines.extend(["## Reviewed findings", *[f"- {item['claim']}" for item in reviewed_findings], ""])
    instruments = state.get("instruments", {})
    for instrument_id, instrument in instruments.items():
        instrument_responses = [item for item in responses if item.get("instrument_id") == instrument_id]
        lines.extend(
            [
                f"## {instrument_id}",
                f"Responses: {len(instrument_responses)} of {len(instrument.get('participants', []))}",
            ]
        )
        privacy = instrument.get("privacy_policy", "attributed")
        if privacy == "organizer-private":
            lines.extend(["Response details withheld: organizer-private.", ""])
            continue
        if privacy == "anonymous-shared" and len(instrument_responses) < 3:
            lines.extend(["Statistics suppressed: anonymous group has fewer than 3 responses.", ""])
            continue
        for question in instrument.get("questions", []):
            key = question["id"].replace("-", "_")
            values = [
                item.get("answers", {}).get(key) for item in instrument_responses if key in item.get("answers", {})
            ]
            if not values:
                continue
            label = question["text"]
            if question["type"] == "budget" and all(isinstance(value, list) for value in values):
                averages = [
                    sum(float(value[index]) for value in values) / len(values) for index in range(len(values[0]))
                ]
                summary = ", ".join(
                    f"{option}: {average:g}" for option, average in zip(question["options"], averages, strict=True)
                )
            elif question["type"] == "rank" and all(isinstance(value, list) for value in values):
                decoded = [
                    [question["options"][item] if isinstance(item, int) else item for item in value] for value in values
                ]
                first_choices: dict[str, int] = {}
                for value in decoded:
                    first_choices[str(value[0])] = first_choices.get(str(value[0]), 0) + 1
                summary = "first-choice counts: " + ", ".join(
                    f"{option}: {count}" for option, count in first_choices.items()
                )
            elif question["type"] in {"linear_scale", "numerical"} and all(
                isinstance(value, (int, float)) for value in values
            ):
                summary = f"mean {sum(values) / len(values):g}; range {min(values):g}–{max(values):g}"
            elif question["type"] in {"yes_no", "multiple_choice", "likert_five"}:
                counts: dict[str, int] = {}
                for value in values:
                    counts[str(value)] = counts.get(str(value), 0) + 1
                summary = ", ".join(f"{value}: {count}" for value, count in counts.items())
            elif question["type"] in {"checkbox", "checkbox_with_other", "top_k"}:
                counts = {}
                for value in values:
                    for selected in value:
                        counts[str(selected)] = counts.get(str(selected), 0) + 1
                summary = ", ".join(f"{value}: {count}" for value, count in counts.items())
            else:
                summary = f"{len(values)} qualitative response(s); reviewed findings above contain the participant-safe synthesis"
            lines.append(f"- {label} — {summary}")
        lines.append("")
    lines.append("Start at the unresolved cruxes. Do not spend meeting time rediscovering these results.")
    return "\n".join(lines)
