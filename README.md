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

## Status

Treffen is in design and early implementation. [SPEC.md](SPEC.md) defines the
proposed v1 contract and [brief.md](brief.md) explains the product. The current
package installs a small discovery CLI; most commands shown in the specification,
tutorial, examples, and this README describe the target v1 interface and are not
implemented yet.

That distinction is deliberate: the repository is public early so the workflow,
instrument design, privacy model, and CLI ergonomics can be reviewed before they
become compatibility commitments.

## Copy and paste into Codex or Claude Code

```text
Set up Treffen and help me prepare this meeting before it happens.

Install the current Treffen and EDSL main branches as one managed uv tool. If uv
is not installed, first run `python -m pip install --upgrade uv`:

uv tool install --upgrade --force \
  --with-executables-from "edsl @ git+https://github.com/expectedparrot/edsl.git@main" \
  "treffen[fielding] @ git+https://github.com/expectedparrot/treffen.git@main"

Verify that both executables resolve from uv's managed tool directory:

uv tool dir --bin
command -v treffen
command -v ep
treffen --help
treffen version
ep --help

If either executable resolves outside the directory printed by `uv tool dir
--bin`, do not use that older installation. Run `uv tool update-shell`, verify
again, or invoke the executable by its absolute path in the uv tool bin
directory.

Start with:

treffen guide

Treat the installed CLI's `--help`, `guide`, and—when implemented—`next` output
as authoritative. Treffen is in early implementation: do not invent or pretend
to run a command merely because it appears in SPEC.md or the design tutorial.
If the installed CLI reports that a needed phase is not implemented, use the
brief, specification, schemas, and examples to help me design the meeting and
clearly identify the implementation boundary.

For implemented workflow phases, run `treffen -C <meeting-dir> next` after each
material action. Do not edit `.treffen/` bookkeeping directly.

Begin by consulting with me. Establish the outcome the meeting must produce,
why it is needed, known facts, suspected disagreements, constraints, invitees,
roles, and privacy expectations. Treat attendance before the meeting only as an
expectation (`expected`, `not_expected`, or `unknown`); record actual attendance
only after the meeting.

Support both Treffen input styles:

1. Prefer a validated JSON bundle for the initial meeting, roster, context, and
   typed instruments so setup does not require one tool call per field.
2. Use small composable commands for consultation, precise changes, review, and
   recovery.

Before applying a bundle, show it to me, validate it, and use `--dry-run`. Treat
bundle application as atomic. Preserve the equivalent granular commands returned
by Treffen for auditability.

Design the elicitation as a real EDSL instrument, not a generic form. Choose
question types for their measurement properties: rank for option ordering,
budget for forced criteria tradeoffs, numerical for factual estimates, labeled
linear scales for confidence, checkbox-with-other or top-k for bounded issue
selection, matrices when shared response options reduce burden, conditional
rules to avoid irrelevant questions, piping for tailored follow-ups, and bounded
QuestionInterview instruments when adaptive probing is useful. Keep surveys
under five minutes and interviews under ten unless I approve otherwise.

Show me the exact survey/interview, participant assignments, disclosure,
attribution policy, expected burden, Humanize configuration, and generated EDSL
artifacts before deployment. Let the EDSL CLI manage authentication:

ep auth status
ep auth login        # only if authentication is missing
ep profiles current  # redacted configuration
ep check

Never display, copy, or commit API keys. Do not create a Humanize survey, send
email, schedule reminders, or run paid model synthesis until I have reviewed the
external action, recipients or response data involved, likely cost, and approved
it.

Humanize may distribute through email or through person-specific links. Email is
optional. If exporting personal links or QR codes, treat them as bearer
credentials: keep the name-to-link table organizer-private and send each person
only their own link.

After collection, preserve the original EDSL Results packages and hashes. Make
response coverage and missing voices explicit. Require every finding to cite its
supporting responses; recompute counts from normalized data; separate factual
cruxes from values cruxes; and treat model-written synthesis as a proposal for
organizer review, never as ground truth.

Build the agenda only from reviewed findings. Put consensus in the pre-read,
resolve factual gaps asynchronously where possible, and allocate synchronous
time to unresolved values, coordination, or decisions. Present hold, shorten,
split, async, and cancel as real alternatives. Do not send participant-facing
materials until I approve the exact revision and its privacy check passes.

After the meeting, ask for notes or a transcript, record actual attendance,
produce the decision record and action items, reconcile the meeting against the
pre-work, and carry unresolved items forward. Stop when the workflow is complete
or when my input or approval is required.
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

An instrument build produces inspectable EDSL packages and a manifest. After
organizer approval, Humanize can create the hosted surveys:

```bash
ep humanize preview --survey .treffen/collection/decision-core/survey.ep

ep humanize create \
  --jobs .treffen/collection/decision-core/jobs.ep \
  --name "Analytics vendor decision prep"
```

### Names and personal links without email

An EDSL AgentList can contain names and stable participant IDs without email.
Humanize generates one tracked, tokenized link per rostered person:

```bash
ep humanize links <human-survey-uuid> \
  --output respondent-links.csv \
  --qr-dir respondent-qr
```

The CSV maps names and traits to personal URLs and optional QR paths. URLs and QR
codes are bearer credentials. Do not print or publish the table; send each person
only their own assignment.

### Optional email and reminders

When the AgentList includes an email trait and a DeliveryMap, Humanize can send
immediate or scheduled invitations and target reminders by response status.
Treffen records those external actions, but does not run them without organizer
approval.

### Retrieve responses

```bash
ep humanize responses <human-survey-uuid> --output responses.ep
treffen -C vendor-decision collection ingest decision-core \
  --results responses.ep
```

The original Results package is copied and hashed before normalization.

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
