# treffen

**A conversational research workflow for meetings that start at the crux.**

<p align="center">
  <img src="docs/assets/treffen-package.png" width="900" alt="Five Expected Parrots preparing for a meeting around a table">
</p>

`treffen` is an agent-first CLI for preparing meetings before they happen. It
helps an organizer define the outcome a meeting must produce, collect focused
input from participants through Expected Parrot, synthesize responses into
traceable findings, and allocate meeting time to what genuinely requires
discussion.

> We don't record meetings. We cause better ones.

**[Open the worked Treffen tutorial](https://expectedparrot.github.io/treffen/)**

Planning a study with Treffen? Read the [workflow guide](GUIDE.md) before drafting the plan. It is available before installation.

## Status

Treffen is in design and early implementation. [SPEC.md](SPEC.md) defines the
proposed v1 contract and [brief.md](brief.md) explains the product. The current
package implements a usable local path through project initialization,
consultation state, plan approval, instrument bundles, collection manifests,
immutable response-package ingestion, evidence-backed finding review, meeting
design, and close-out. State-aware guidance is available through
`treffen agent next` (also available as `treffen next`). Commands involving
hosted Expected Parrot execution remain explicit, organizer-approved external
steps; some advanced commands in the specification are still target-v1 design.

That distinction is deliberate: the repository is public early so the workflow,
instrument design, privacy model, and CLI ergonomics can be reviewed before they
become compatibility commitments.

## Copy and paste into Codex or Claude Code

```text
Set up Treffen and help me prepare this meeting before it happens.

Install the current Treffen and EDSL main branches as one managed uv tool. If
`uv` is not installed, first run `python -m pip install --upgrade uv`:

uv tool install --upgrade --force \
  --with-executables-from "edsl @ git+https://github.com/expectedparrot/edsl.git@main" \
  "treffen[fielding] @ git+https://github.com/expectedparrot/treffen.git@main"

Verify the installation:

command -v treffen
command -v ep
treffen --help
treffen version
ep --help

Then check whether Expected Parrot authentication is configured:

ep auth status

If authentication is missing, ask me to run `ep auth login`. Never ask me to
paste an Expected Parrot API key into the chat, and never print, copy, or commit
the key.

Once installation and authentication are ready, use Treffen's agent guidance:

treffen agent next

Follow that output as authoritative, rerunning it after each material action.
Stop whenever it asks for my input or approval. Do not invent commands from the
specification or edit `.treffen/` bookkeeping directly.
```

## Why upstream meeting work?

Most meeting products work downstream: they record, transcribe, and summarize
whatever happened. Treffen works upstream, where avoidable meeting time is
created. It moves context-setting, opinion formation, factual-gap discovery, and
routine updates before the meeting so synchronous time can begin with the real
question.

A single meeting is the unit of value. An organizer should be able to use Treffen
for a meeting tomorrow without adopting a calendar platform or rolling out a
team-wide process.

## When to use Treffen

Treffen is a good fit when useful participant input can improve the meeting:

- A decision meeting has multiple options, hidden assumptions, or repeated
  postponements.
- A retrospective would otherwise discover themes by going around the room.
- A status sync should cover blockers and surprises rather than every on-track
  update.
- A consequential participant is not expected to attend but their constraints
  should still shape the discussion.
- Quiet voices need a way to influence the agenda before live conversation.
- The organizer is unsure whether the meeting should be held, shortened, split,
  or replaced with an asynchronous update.

Pre-work is not always appropriate. Written positions can harm some negotiations,
sensitive personnel conversations may require stronger controls, and genuinely
creative or relationship-building sessions should not be forced into premature
convergence. The consultation should say so.

## The workflow

```text
consult → elicit → synthesize → design → close out
```

### 1. Consult

The organizer and calling agent establish:

- the outcome the meeting must produce;
- its decision owner or accountable facilitator;
- why the issue requires synchronous time;
- known facts versus hypotheses;
- suspected factual and values disagreements;
- participants, roles, and attendance expectations;
- collection depth and privacy policy; and
- what would make the meeting unnecessary.

The result is a reviewable plan, not a questionnaire generated from the meeting
title alone.

### 2. Elicit

Treffen builds typed EDSL surveys and adaptive interviews and delegates hosting,
person-specific links, optional email delivery, reminders, completion tracking,
and Results retrieval to Expected Parrot Humanize.

Survey assignments target less than five minutes. Adaptive interviews target
less than ten. Participants closest to a factual or strategic crux can receive
an interview while peripheral or input-only participants receive a shorter
structured survey.

### 3. Synthesize

Raw responses become reviewable findings:

- **Consensus** — what does not need meeting time.
- **Factual crux** — incompatible estimates or beliefs that can be checked.
- **Values crux** — different priorities, risk tolerances, or preferences.
- **Theme** — a recurring idea with recomputed participant and response counts.
- **Exception** — a blocker, surprise, or decision request above the discussion
  threshold.
- **Gap** — missing input, unanswered questions, absent evidence, or low coverage.
- **Action candidate** — an asynchronous fix or proposed meeting action.

Every finding retains response references and counterevidence. Generated prose
cannot invent counts or sever the connection to raw evidence.

### 4. Design

Reviewed findings produce:

- a time-boxed agenda where minutes follow disagreement;
- a participant-safe pre-read;
- asynchronous fix-it messages for factual gaps and missing inputs;
- an on-track digest for status meetings; and
- a reasoned recommendation to `hold`, `shorten`, `split`, move `async`, or
  `cancel`.

The organizer approves the exact participant-facing revision. New responses or
edited findings make that approval stale.

### 5. Close out

Notes or a transcript produce:

- a decision record with options, crux, dissent, owner, and date;
- action items and unresolved questions;
- actual attendance, separate from earlier expectations;
- a reconciliation of what the pre-work found or missed; and
- carry-forward state for a recurring meeting.

## Launch meeting types

| Meeting | Primary synthesis | Typical EDSL instrument |
| --- | --- | --- |
| **Decision** | Map factual and values disagreement | Rank options, budget decision criteria, scale confidence, collect numerical estimates, and interview central experts. |
| **Retrospective** | Cluster and count themes | Matrix-rate earlier actions, checkbox/other for issues, top-k priorities, conditional incident detail, and optional anonymous interviews. |
| **Status sync** | Filter exceptions | Matrix status across workstreams, yes/no exception gate, blocker categories, numerical schedule delta, and top-k help requests. |

Meeting types are declarative templates. They seed questions and synthesis rules;
they do not prevent the organizer from adapting an instrument to the actual
meeting.

## EDSL instrument design

Treffen preserves Humanize-supported EDSL question types and survey logic rather
than flattening elicitation into multiple-choice and free-text questions.

| Research need | EDSL capability |
| --- | --- |
| Order options or criteria | `QuestionRank` |
| Force tradeoffs among criteria | `QuestionBudget` |
| Collect estimates with valid bounds | `QuestionNumerical` |
| Measure confidence or readiness | `QuestionLinearScale` with endpoint labels |
| Select bounded risks, blockers, or themes | `QuestionCheckBoxWithOther` or `QuestionTopK` |
| Rate several items on one common scale | `QuestionMatrix` |
| Adaptively probe reasoning | `QuestionInterview` with a guide and turn bound |
| Avoid irrelevant questions | skip, stop, and jump rules |
| Tailor a follow-up | answer and option piping |
| Preserve comparable fields inside an interview | structured numerical and multiple-choice interview questions |

The complete vendor-decision example uses two instruments:

- [decision-core](examples/vendor-decision/instruments.json): rank, budget,
  linear scale, checkbox-with-other, yes/no branching, and a piped rationale;
- [migration-interview](examples/vendor-decision/instruments.json): an eight-turn
  adaptive interview with a hidden [coverage checklist](examples/vendor-decision/migration-checklist.json)
  and structured numerical/multiple-choice questions.

## Two input styles: JSON and granular commands

Both interfaces are required. They share one domain model and produce the same
semantic event log.

### Atomic JSON bundles

Bundles let an agent create or revise many related entities in one validated
operation:

```bash
treffen schema validate examples/vendor-decision/meeting.json
treffen init vendor-decision \
  --input examples/vendor-decision/meeting.json \
  --dry-run
treffen init vendor-decision \
  --input examples/vendor-decision/meeting.json

treffen schema validate examples/vendor-decision/instruments.json
treffen -C vendor-decision apply \
  --input examples/vendor-decision/instruments.json \
  --dry-run
treffen -C vendor-decision apply \
  --input examples/vendor-decision/instruments.json
```

Bundle application is atomic: all entities validate and commit, or none do.
Reapplying identical content is a no-op. Unknown fields fail rather than silently
disappearing. The response includes equivalent granular commands for auditability.

Published schemas:

- [meeting-bundle.schema.json](docs/schemas/meeting-bundle.schema.json)
- [instrument-bundle.schema.json](docs/schemas/instrument-bundle.schema.json)

### Small composable commands

Granular commands are better when the organizer changes one fact or the agent is
conducting consultation interactively:

```bash
treffen -C vendor-decision context add \
  --kind constraint \
  --text "Year-one spend cannot exceed $120,000."

treffen -C vendor-decision participant update marco \
  --attendance expected

treffen -C vendor-decision question update decision-core ranking-confidence \
  --option-label "0=Very tentative" \
  --option-label "10=Very confident"
```

Use a bundle to avoid repetitive setup. Use granular commands for judgment,
review, and precise change. Neither path bypasses approval gates.

## Expected Parrot Humanize

Treffen owns the meeting workflow and local evidence trail. Expected Parrot owns
web presentation and collection.

## Rehearse with synthetic personas

Treffen can exercise the same workflow without Humanize or real participants.
Install the simulation extra, configure one organizer persona and one attendee
persona for every participant, then run the approved instruments directly with
EDSL:

```bash
python -m pip install -e ".[simulation]"
```

```json
{
  "organizer": {
    "display_name": "Olivia",
    "traits": {"role": "facilitator"},
    "instructions": "Seek a clear decision and preserve dissent."
  },
  "attendees": [
    {
      "participant_id": "priya",
      "display_name": "Priya",
      "traits": {"role": "decision owner", "priority": "speed"}
    }
  ]
}
```

```bash
treffen -C vendor-decision simulate configure --input personas.json
treffen -C vendor-decision simulate survey --model gpt-4o-mini
treffen -C vendor-decision simulate synthesize --model gpt-4o-mini

# Review every generated finding before it can shape the agenda.
treffen -C vendor-decision synthesis list
treffen -C vendor-decision synthesis review <finding-id> --approve
treffen -C vendor-decision design build
treffen -C vendor-decision design approve

treffen -C vendor-decision simulate meeting --model gpt-4o-mini --max-turns 12
```

`simulate survey` uses EDSL directly and writes full results plus normalized
response references under `.treffen/simulation/`. `simulate meeting` uses the
[Expected Parrot Conversation package](https://github.com/expectedparrot/conversation)
for a transcript-aware, turn-taking discussion. The organizer is the focal
speaker, alternating with attendees to facilitate the approved agenda. The full
conversation is retained as EDSL Results and as a readable transcript before
the organizer persona creates the follow-up report. All resulting material is
labeled synthetic and kept separate from actual participant evidence and
close-out.

Local EDSL execution does not necessarily mean offline inference. The selected
model may use a remote provider. `simulate survey` and `simulate synthesize`
support `--disable-remote-inference` where the configured EDSL model permits it.
The current Conversation package runs turns through Expected Parrot Coop, so
`simulate meeting --disable-remote-inference` fails explicitly instead of
silently using remote inference.

An instrument build produces inspectable EDSL packages and a manifest. After
organizer approval, Humanize can create the hosted surveys:

```bash
ep humanize preview --survey .treffen/collection/decision-core/survey.ep

treffen collection deploy decision-core --approve \
  --name "Analytics vendor decision prep"
```

### Names and personal links without email

An EDSL AgentList can contain names and stable participant IDs without email.
Humanize generates one tracked, tokenized link per rostered person:

```bash
treffen collection respondents decision-core \
  --output respondent-records.json
```

The response maps names and traits to personal URLs. URLs are bearer credentials.
Do not print or publish the file; send each person
only their own assignment.

### Optional email and reminders

When the AgentList includes an email trait and a DeliveryMap, Humanize can send
immediate or scheduled invitations and target reminders by response status.
Treffen records those external actions, but does not run them without organizer
approval.

### Retrieve responses

```bash
treffen collection fetch decision-core
```

Treffen asks Humanize for a native Results package, then copies, hashes, and
normalizes it. `collection ingest --results responses.ep` remains available for
packages retrieved separately.

## Attendance is expectation, then observation

Before a meeting, attendance is rarely certain. Treffen records only:

- `expected`
- `not_expected`
- `unknown`

After the meeting, close-out records the separate outcome:

- `attended`
- `absent`
- `unknown`

An attendee expected to come may be absent; someone not expected may appear.
Collection assignments are independent of attendance expectations, so important
input is not lost merely because someone may not be in the room.

## Privacy and approvals

V1 defines three collection policies:

- `attributed` — names may appear in organizer and shared outputs;
- `anonymous-shared` — the organizer's raw store may retain identity, while
  participant-facing artifacts must remove it;
- `organizer-private` — individual answers or attributable paraphrases stay in
  organizer-only artifacts.

`anonymous-shared` is not organizer-blind anonymity. Strong anonymity against
the organizer would require a trusted remote aggregation service.

Hard review gates occur before:

1. collection deployment;
2. outbound email or scheduled reminders;
3. paid or sensitive-response model execution;
4. participant-facing agenda and pre-read export; and
5. final decision-record approval.

## Output contract

Every command emits exactly one versioned JSON envelope on stdout by default:

```json
{
  "schema_version": "1.0",
  "command": "treffen ...",
  "status": "ok",
  "data": {},
  "artifacts": [],
  "warnings": [],
  "errors": [],
  "next_steps": []
}
```

Errors use a nonzero exit status and structured `code`, `message`, and `hint`
fields. Progress goes to stderr. `--human` changes presentation, not semantics or
artifact creation.

## Intended project layout

```text
<meeting>/
  .treffen/
    project.json
    events/
    participants.json
    plan/
    collection/
      <instrument-id>/
        survey.ep
        jobs.ep
        agent_list.ep
        humanize-schema.json
        remote.json
        raw/
        normalized.jsonl
    synthesis/
      <run-id>/
        findings.jsonl
        review.json
    design/
      <version>/
        agenda.md
        pre-read.md
        fixits.md
        recommendation.json
    closeout/
      decision-record.md
      actions.json
      reconciliation.json
      carry-forward.json
  exports/
```

`.treffen/` is inspectable local bookkeeping but should be mutated through the
CLI. `exports/` contains deliberate organizer or participant-facing artifacts;
raw responses never belong there.

## Install the current development package

```bash
git clone https://github.com/expectedparrot/treffen.git
cd treffen
python -m pip install -e ".[dev]"

treffen --help
treffen guide
treffen --human guide
```

To install the fielding integration too:

```bash
python -m pip install -e ".[dev,fielding]"
```

## Documentation and examples

- [Worked HTML tutorial](https://expectedparrot.github.io/treffen/)
- [V1 specification](SPEC.md)
- [Product brief](brief.md)
- [Vendor decision meeting bundle](examples/vendor-decision/meeting.json)
- [Vendor decision instrument bundle](examples/vendor-decision/instruments.json)
- [Meeting bundle schema](docs/schemas/meeting-bundle.schema.json)
- [Instrument bundle schema](docs/schemas/instrument-bundle.schema.json)

## Development

```bash
python -m pip install -e ".[dev]"
ruff check treffen tests
pytest -q
python -m build --wheel
```

The initial CI matrix runs Python 3.11 and 3.12.

## License

[MIT](LICENSE) © 2026 Expected Parrot, Inc.
