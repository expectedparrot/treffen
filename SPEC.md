# treffen — Specification

An agent-first, file-based CLI for preparing meetings before they happen. It
helps an organizer define the outcome a meeting must produce, collect the right
input from participants through Expected Parrot, synthesize that input into
traceable findings, and design a meeting around the issues that genuinely need
discussion.

> *treffen* — German for “meeting” or “to meet.”

This document specifies the proposed v1. It is intentionally concrete enough to
implement, while keeping unresolved product choices in [Open questions](#open-questions).

## Product contract

The unit of work is one meeting. The organizer is the user. A useful project can
be created for a meeting tomorrow without adopting a new calendar, recorder, or
team-wide system.

The core workflow is:

```text
consult → elicit → synthesize → design → close out
```

`treffen` works upstream of the meeting. It does not record, transcribe, or join
meetings. Its job is to move context-setting, opinion formation, and factual-gap
discovery before the meeting so synchronous time starts at the crux.

The CLI is designed to be driven by either a person or a coding agent:

- JSON envelopes on stdout by default; `--human` for readable rendering.
- Small, resumable commands over inspectable local files.
- A state-aware `guide` and canonical `next` command.
- Explicit organizer approval before collection is published or participant-
  facing material is finalized.
- Raw responses, derived claims, and distributed artifacts retain provenance.
- External collection and model execution happen at an explicit Expected Parrot
  boundary.

## Goals

V1 should:

1. Turn an initially vague meeting description into an approved meeting brief
   and elicitation plan.
2. Support decision meetings, retrospectives, and status syncs through
   declarative meeting-type templates.
3. Build short surveys and adaptive interview jobs for Expected Parrot.
4. Ingest response packages and preserve the original evidence.
5. Produce findings with claim-level citations to participant responses.
6. Distinguish factual disagreements from values or preference disagreements.
7. Draft an agenda, pre-read, async fix-it messages, and a recommendation to
   hold, shorten, cancel, or redesign the meeting.
8. Require organizer review before any participant-facing output is published.
9. Create a decision record from pasted or uploaded notes after the meeting.
10. Carry open items and recurring themes into the next occurrence of a series.

## Non-goals for v1

- Calendar scheduling, invite management, or calendar-provider integrations.
- Meeting recording, live facilitation, or transcription.
- A general-purpose survey authoring UI.
- A separate treffen-owned email or Slack delivery service; email delivery is
  delegated to Expected Parrot Humanize.
- Direct imports from recorder vendors.
- Organization-wide meeting analytics or employee evaluation.
- Perfect anonymity against an organizer who can inspect local raw data.
- Fully automatic publication or cancellation of meetings.

## Design principles

### The organizer remains accountable

The agent may recommend that a meeting be shortened, cancelled, or split, but
it does not act on the calendar. It may draft messages, but the organizer sends
them. Every elicitation plan and participant-facing artifact has a review gate.

### Evidence before prose

Every finding is a structured claim backed by response references. Agendas and
pre-reads are projections of approved findings, not independent model-written
summaries. Unsupported claims are validation errors, not stylistic defects.

### Privacy is a data-flow property

Attribution policy is declared before collection and stored with every response.
Raw, organizer-only, anonymized, and participant-facing artifacts are distinct.
The system never silently broaden access to information.

### Local state, external fielding

`treffen` owns meeting definition, provenance, Expected Parrot artifact
construction, response ingestion, synthesis, review, and exports. Expected
Parrot owns survey administration, Humanize links, model conversations, and
Results packages. The calling agent owns authentication and execution.

### One directory, one meeting

Each meeting is a portable project directory. Commands accept `-C <meeting-dir>`
and otherwise walk upward to find `.treffen/`. There is no global active-project
selector.

### Honest low signal

Response counts, missing roles, unanswered prompts, and confidence limits are
first-class output. The tool must prefer “3 of 8 responded; insufficient signal”
over a confident synthesis from a thin sample.

## Roles

- **Organizer** — creates the project, approves collection and outputs, and can
  see organizer-private evidence.
- **Participant** — receives a survey or interview and a disclosure explaining
  how responses will be used.
- **Input-only participant** — someone not expected to attend whose input is
  nevertheless collected. Attendance before the meeting is only an expectation;
  actual attendance is recorded during close-out.
- **Calling agent** — conducts the natural-language consultation, proposes CLI
  mutations, runs approved Expected Parrot workflows, and drafts narrative text.
- **Expected Parrot** — renders/administers instruments and returns responses.
- **treffen** — validates and records state, builds artifacts, computes
  deterministic summaries, manages review gates, and exposes next actions.

## Meeting types

Meeting types are versioned declarative templates. They provide consultation
prompts, elicitation seeds, a default attribution policy, synthesis rules, and
an agenda skeleton. Templates supply defaults; the approved plan is authoritative.

### Decision meeting

- Required outcome: a decision, decision owner, and deadline.
- Default elicitation: current lean, reasoning, assumptions, confidence, what
  would change the participant's mind, and option-specific evidence.
- Primary synthesis: consensus, factual disagreements, values cruxes, missing
  decision criteria, and veto constraints.
- Default agenda: confirm shared facts, discuss values cruxes, choose, assign.

### Retrospective

- Required outcome: one or more experiments or actions with owners.
- Default elicitation: what helped, what hurt, evidence/examples, suggested
  change, and status of prior actions.
- Default attribution: anonymous in participant-facing artifacts.
- Primary synthesis: themes with counts, exceptions, repeated themes, and
  action candidates.
- Default agenda: prior actions, top themes, choose experiments, assign.

### Status sync

- Required outcome: unblock exceptions and coordinate changed plans.
- Default elicitation: status, change since last update, blocker, decision/help
  needed, owner, and relevant deadline.
- Primary synthesis: on-track digest, blockers, surprises, dependencies, and
  missing owners.
- Default agenda: blockers and decisions only.
- Strong default: recommend cancellation when there are no exceptions.

Adding another type should require a template and tests, not a new storage
model. Custom meetings may start from the closest type and override its plan.

## Workflow and gates

### 1. Consult

The calling agent asks the organizer about the intended outcome, history,
attendees, known facts, suspected disagreements, constraints, sensitivity, and
what failure would look like. It records facts as small CLI commands, then asks
`treffen plan propose` to render the current proposal.

The proposal includes:

- required meeting outcome;
- whether a meeting is the right medium;
- participants and roles, including people not expected to attend;
- hypotheses to test rather than assume;
- per-person collection mode and rationale;
- disclosure and attribution policy;
- response deadline and time-budget estimate;
- anticipated synthesis and agenda shape.

`treffen plan approve` is the first hard gate. Instrument building is allowed
before approval for preview purposes, but publishing or running collection is not.

### 2. Elicit

An approved plan produces one or more instruments. Survey instruments target a
completion time under five minutes; interview instruments target under ten.
Modes can be mixed within one meeting and can vary by participant.

Every instrument begins with a plain-language disclosure containing:

- why input is being collected;
- whether responses are attributed, anonymous in shared outputs, or private to
  the organizer;
- who will see raw and synthesized responses;
- how input from people not expected to attend will be represented;
- an estimated completion time.

`treffen collection build` writes inspectable Expected Parrot `.ep` packages
and a manifest, but does not publish them. Surveys use ordinary EDSL question
types. Adaptive interviews use `QuestionInterview`, including its interview
guide and maximum-turn bound, with a Humanize schema selecting text, voice, or
both. The schema may also configure an interviewer checklist, structured
multiple-choice/numerical questions during the interview, and its end policy.

`treffen collection deploy` delegates publication to `ep humanize create`. It
attaches an EDSL `AgentList` containing the participant roster. Each agent has a
stable treffen participant ID and display name; email is optional. When email
delivery is requested, a `DeliveryMap` maps the email channel to the email
trait. Humanize then
provides:

- one general respondent URL and an organizer admin URL;
- a unique access-token URL and tracked response status for every rostered
  participant;
- immediate or scheduled respondent email delivery;
- targeted reminders filtered by response or delivery status;
- dispatch, delivery, bounce, and completion status; and
- standard EDSL Results retrieval.

Before deployment or delivery, the calling agent shows the organizer the
instrument, recipients, disclosure, subject, body, timing, and any model-backed
interview cost. Deployment and each outbound delivery are explicit approval-
gated external writes.

For rostered meetings, person-specific links are the default because they enable
completion tracking and safe targeted reminders. Email is not required: an
AgentList containing names is enough to create a name-to-link table for the
organizer to distribute manually through Slack, Teams, direct message, or any
other channel. The general respondent URL is available for open-link collection,
but submissions through it are not associated with a rostered respondent.
`treffen` may export personalized message drafts, but does not post them.

Possession of a person-specific URL is sufficient to answer as that participant,
so the table and its links must be treated as bearer credentials. Shared channel
distribution should use individual direct messages, not a public roster of all
participant links.

Results are added with `collection ingest`. The original package is copied into
the meeting store, hashed, and never rewritten. Re-ingestion is idempotent by
source hash and response identity.

### 3. Synthesize

`treffen synthesis build` normalizes survey and interview responses into a
common response schema, performs deterministic counts where possible, and
creates a synthesis job for semantic work. The external job boundary is the
same as collection: inspect, approve paid execution, run with `ep`, ingest.

The resulting finding types are:

- `consensus` — a claim broadly supported and not meaningfully contested;
- `crux_factual` — incompatible beliefs that can in principle be checked;
- `crux_values` — different priorities, risk tolerances, or preferences;
- `theme` — a recurring idea with participant and response counts;
- `exception` — a blocker, surprise, changed plan, or item above a declared
  discussion threshold;
- `gap` — a missing voice, dodged question, missing fact, or insufficient sample;
- `action_candidate` — a proposed async fix or meeting action.

Each finding must include evidence references, counterevidence references when
present, affected participants, an explanation, and a confidence label. Counts
are computed from normalized data rather than accepted from model prose.

For attributed collection, citations may name participants. For anonymous
shared output, citations use stable non-identifying source IDs and participant
names are forbidden by validation.

### 4. Design

Only reviewed findings feed meeting design. `treffen design build` creates:

- `agenda.md` with time boxes, intended outcome per item, owner/facilitator,
  and finding citations;
- `pre-read.md` containing context, consensus, resolved facts, and questions to
  consider without disclosing private material;
- `fixits.md` with organizer-copyable drafts for resolving factual gaps,
  chasing missing input, or correcting shared context;
- `recommendation.json` with `hold`, `shorten`, `cancel`, `async`, or `split`,
  reasons, confidence, and conditions that would change the recommendation.

Time allocation follows evidence rather than equal slicing. Consensus receives
confirmation time, unresolved values cruxes receive discussion time, factual
gaps are assigned async when feasible, and on-track status goes to the digest.

`treffen design approve` is the second hard gate. It snapshots the exact
participant-facing artifacts and source finding versions. Later changes make
the approval stale and require re-approval.

### 5. Close out

After the meeting, `treffen closeout add-notes` accepts Markdown, text, or a
transcript file. V1 does not fetch from recorder services.

`treffen closeout build` drafts:

- a decision record: options, positions, crux, decision, dissent, owner, and
  relevant date;
- action items with owner and due date when known;
- a reconciliation of which pre-meeting cruxes were resolved, remained open, or
  proved misleading;
- newly discovered issues that the elicitation missed;
- carry-forward seeds for the next occurrence.

The organizer reviews the record before `closeout approve`. Missing owners and
unresolved decisions remain explicit validation warnings.

## Recurring meetings

A standalone meeting may declare a `series_id`. Close-out produces a small
`carry-forward.json` artifact, which can seed another meeting with:

- unresolved decisions and action items;
- previous action status questions;
- recurring themes and their occurrence count;
- participant roster suggestions;
- lessons about questions that produced weak or useful signal.

The next meeting copies this artifact on `init --from <prior-meeting-dir>`; it
does not share mutable state with the previous project. This keeps each meeting
portable and its historical record stable.

## Privacy and anonymity

V1 supports three policies per instrument:

- `attributed` — participant names may appear in organizer and shared outputs;
- `anonymous-shared` — the organizer's local raw store may contain identity,
  but shared artifacts must remove it;
- `organizer-private` — individual responses and attributable paraphrases may
  appear only in organizer-private artifacts.

`anonymous-shared` is accurately named: it promises anonymity in shared output,
not anonymity from the organizer operating the local project. The disclosure
must say this. Strong organizer-blind anonymity would require a trusted remote
aggregation service and is outside v1.

Before an anonymous artifact can be approved, `privacy check` scans it for:

- names, emails, and roster identifiers;
- verbatim or near-verbatim distinctive phrases;
- self-identifying role or incident combinations;
- cells or themes with a group size below the configured threshold (default 3);
- citations that could be joined back to the raw response map.

The check produces findings, not silent rewrites. `privacy generalize` may draft
safer wording, but the organizer reviews the result. V1 does not send flagged
text back to respondents for rephrasing.

## Project storage

```text
<meeting>/
  .treffen/
    project.json                 # identity, schema, type, phase, series
    events/
      00000001.json              # immutable semantic mutations
      ...
    cache/
      state.json                 # derived; safe to rebuild
    participants.json            # derived roster and collection assignments
    plan/
      draft.json
      approved.json
    collection/
      <instrument-id>/
        manifest.json
        survey.ep
        agent_list.ep             # roster, names, optional email, participant ids
        humanize-schema.json      # presentation/interview configuration
        remote.json               # Humanize UUID, admin/general URLs, settings
        respondent-links.csv      # sensitive; tokenized person-specific URLs
        deliveries.jsonl          # invitations/reminders and delivery status
        raw/                      # copied, hashed Results packages
        normalized.jsonl
    synthesis/
      <run-id>/
        manifest.json
        jobs.ep
        raw/
        findings.jsonl
        review.json
    privacy/
      <check-id>.json
    design/
      <version>/
        agenda.md
        pre-read.md
        fixits.md
        recommendation.json
        approval.json
    closeout/
      source/
      decision-record.md
      actions.json
      reconciliation.json
      carry-forward.json
      approval.json
  exports/                       # explicitly generated shareable artifacts
```

The event log records user-authored state changes and artifact registrations;
bulk responses and generated files live outside the log and are referenced by
content hash. A lock serializes mutations. Derived cache state is rebuildable.

Raw responses never appear in `exports/`. Commands that export shared material
must know its audience and validate the applicable privacy policy first.

## Core data model

### Project

```json
{
  "id": "vendor-selection-2026-08-13",
  "title": "Choose an analytics vendor",
  "meeting_type": "decision",
  "scheduled_at": "2026-08-13T14:00:00-04:00",
  "duration_minutes": 30,
  "timezone": "America/New_York",
  "series_id": null,
  "schema_version": "1.0"
}
```

### Participant

```json
{
  "id": "alice",
  "display_name": "Alice",
  "role": "Engineering lead",
  "attendance_expectation": "expected",
  "attendance_outcome": "unknown",
  "collection_mode": "interview",
  "instrument_id": "decision-core",
  "privacy_policy": "attributed"
}
```

`attendance_expectation` is `expected`, `not_expected`, or `unknown`.
`attendance_outcome` remains `unknown` until close-out, when it may become
`attended` or `absent`. Collection mode is `survey`, `interview`, or `none`.

### Normalized response

```json
{
  "response_id": "rsp_...",
  "participant_id": "alice",
  "instrument_id": "decision-core",
  "question_id": "migration-estimate",
  "answer": "Six weeks",
  "structured": {"value": 6, "unit": "weeks"},
  "privacy_policy": "attributed",
  "source": {"package_hash": "sha256:...", "row": 17}
}
```

### Finding

```json
{
  "finding_id": "fnd_...",
  "kind": "crux_factual",
  "claim": "Migration estimates range from two to six weeks.",
  "evidence": ["rsp_a", "rsp_b"],
  "counterevidence": [],
  "participants": ["alice", "chen"],
  "counts": {"responses": 2, "eligible": 6},
  "confidence": "medium",
  "discussion_value": "resolve_async",
  "review_status": "pending"
}
```

Review status is `pending`, `approved`, `edited`, or `rejected`. Edits preserve
the generated predecessor and evidence links.

## Bulk JSON input

Small commands and bulk input are two views of the same domain model. Small
commands are best for consultation, correction, and review. JSON bundles let an
agent create or revise a complete meeting or instrument without twenty tool
round trips.

```text
treffen init <dir> --input <bundle.json> [--dry-run]
treffen -C <dir> apply --input <bundle.json> [--dry-run]
treffen schema show meeting-bundle|instrument-bundle
treffen schema validate <bundle.json>
```

`init --input` accepts project metadata plus any initial organizer state.
`apply --input` merges entities by stable ID. The entire bundle is validated and
committed atomically: either every semantic event is appended, or none is. It
returns the equivalent small commands in `data.equivalent_commands`, making the
mutation auditable and teachable. Reapplying an identical bundle is a no-op;
conflicting existing IDs fail unless the bundle explicitly declares an update.
Bulk input never bypasses plan, external-execution, privacy, design, or close-out
approval gates.

```json
{
  "schema_version": "treffen.meeting-bundle/1.0",
  "project": {
    "title": "Choose an analytics vendor",
    "meeting_type": "decision",
    "scheduled_at": "2026-08-13T14:00:00-04:00",
    "duration_minutes": 30,
    "timezone": "America/New_York"
  },
  "outcome": {
    "text": "Choose Buildly, MetricFlow, or an internal build",
    "decision_owner": "priya"
  },
  "participants": [
    {
      "id": "priya",
      "display_name": "Priya Shah",
      "role": "Decision owner",
      "attendance_expectation": "expected"
    },
    {
      "id": "marco",
      "display_name": "Marco Ruiz",
      "role": "Finance",
      "attendance_expectation": "not_expected"
    }
  ],
  "context": [
    {"id": "history-1", "kind": "history", "text": "The decision was postponed twice."},
    {"id": "hypothesis-1", "kind": "hypothesis", "text": "Migration estimates may differ."}
  ]
}
```

Instrument bundles use the same durable question fields exposed by individual
`question add` commands and include flow, group, and Humanize presentation data:

```json
{
  "schema_version": "treffen.instrument-bundle/1.0",
  "instruments": [
    {
      "id": "decision-core",
      "participants": ["priya", "marco"],
      "privacy_policy": "attributed",
      "questions": [
        {
          "id": "option-ranking",
          "type": "rank",
          "text": "Rank the options from most to least preferred.",
          "options": ["Buildly", "MetricFlow", "Internal build"],
          "num_selections": 3,
          "required": true
        }
      ],
      "groups": [{"id": "preferences", "from": "option-ranking", "to": "option-ranking"}],
      "skip_rules": []
    }
  ]
}
```

The JSON schemas are packaged with Treffen, returned by `schema show`, used by
the CLI validator, and published in the documentation. Unknown keys fail
validation so a misspelled constraint cannot silently disappear.

## Command surface

```text
treffen init <dir> [--input <bundle.json>] [--dry-run]
                   [--type decision|retro|status --title "..."]
                    [--scheduled-at ISO8601] [--duration-minutes N]
                    [--series ID] [--from <prior-meeting-dir>]
treffen -C <dir> guide
treffen -C <dir> next
treffen -C <dir> status
treffen -C <dir> validate
treffen -C <dir> log
treffen -C <dir> show [project|plan|responses|findings|design|closeout]
treffen -C <dir> apply --input <bundle.json> [--dry-run]
treffen schema show meeting-bundle|instrument-bundle
treffen schema validate <bundle.json>

treffen participant add <id> --name "..." [--role "..."]
                         [--attendance expected|not_expected|unknown]
treffen participant update <id> [options]
treffen participant remove <id>
treffen participant list

treffen context add --kind fact|hypothesis|constraint|history --text "..."
                    [--source "..."]
treffen context remove <context-id>
treffen outcome set --text "..." [--decision-owner <participant-id>]

treffen plan propose
treffen plan set-mode <participant-id> survey|interview|none
treffen plan set-privacy <instrument-id> attributed|anonymous-shared|organizer-private
treffen plan set-deadline <ISO8601>
treffen plan approve [--revision <hash>]
treffen plan reopen

treffen question add <instrument-id> --id <id> --text "..." --type <type>
                     [--purpose "..."] [--required]
                     [--option <value>...] [--item <value>...]
                     [--min-value N] [--max-value N]
                     [--min-selections N] [--max-selections N]
                     [--num-selections N] [--budget-sum N]
                     [--option-label <value=label>...]
                     [--interview-guide "..."] [--max-turns N]
treffen question update <instrument-id> <question-id> [options]
treffen question remove <instrument-id> <question-id>
treffen instrument rule add <instrument-id> --after <question-id>
                             --when <expression> --goto <question-id|end>
treffen instrument skip add <instrument-id> --question <question-id>
                             --when <expression>
treffen instrument followups add <instrument-id> --from <question-id>
                                  --template <question-id>
treffen instrument group add <instrument-id> <group-id> --from <id> --to <id>
treffen instrument interview configure <instrument-id> <question-id>
                                        [--mode text|voice|both]
                                        [--interviewer-name "..."]
                                        [--checklist <json>]
                                        [--structured-question <type>...]
                                        [--end-policy respondent|interviewer_gated]
                                        [--lock-after-complete]
treffen instrument show <instrument-id> [--format summary|json|python]
treffen instrument preview <instrument-id>

treffen collection build [--instrument <id>]
treffen collection deploy <instrument-id>
treffen collection register <instrument-id> --human-survey <uuid>
treffen collection links <instrument-id> [--output <csv>]
treffen collection deliver <instrument-id> --name "..." [--subject "..."]
                           [--template <html>] [--participant <id>...]
treffen collection remind <instrument-id> --not-started|--incomplete
                          [--schedule-at <ISO8601>]
treffen collection delivery-status <instrument-id> [--delivery <uuid>]
treffen collection ingest <instrument-id> --results <results.ep>...
treffen collection status

treffen synthesis build
treffen synthesis ingest <run-id> --results <results.ep>...
treffen synthesis review <finding-id> --approve|--reject
treffen synthesis edit <finding-id> --claim "..."
treffen synthesis list [--kind <kind>] [--review <status>]
treffen synthesis show <finding-id>

treffen privacy check [--audience participants] [--path <artifact>]
treffen privacy generalize <check-id>

treffen design build
treffen design show [agenda|pre-read|fixits|recommendation]
treffen design approve [--revision <hash>]
treffen design reopen
treffen export --audience organizer|participants --format md|html --output <dir>

treffen closeout add-notes <path>
treffen closeout attendance set <participant-id> attended|absent|unknown
treffen closeout build
treffen closeout approve [--revision <hash>]
treffen closeout show
```

Commands should favor explicit values and files over an interactive prompt. The
calling agent provides conversation; the CLI remains scriptable and testable.

## `guide` and `next`

`guide` returns the complete state-aware workflow contract: current phase,
readiness, quality checks, review requirements, privacy warnings, and reporting
guidance. `next` returns the smallest currently valid action or checkpoint.

An example `next` response during collection:

```json
{
  "phase": "collect",
  "blocked": false,
  "action": {
    "kind": "external_execution",
    "requires_approval": true,
    "commands": ["ep run ..."],
    "then": "treffen collection ingest ..."
  },
  "reason": "The approved interview instrument has not been fielded.",
  "warnings": []
}
```

The workflow may move backward: changing an approved plan invalidates downstream
collection builds; ingesting new responses makes synthesis and design stale;
editing approved findings makes design approval stale.

## Output contract

Every command writes exactly one JSON envelope to stdout by default. Progress
and diagnostics go to stderr.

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

Failures return nonzero and structured errors with `code`, `message`, and
`hint`. `--human` changes presentation only, never semantics or file output.
`--quiet` suppresses nonessential stderr but not the JSON envelope.

## Expected Parrot integration

Generated EDSL objects use git-backed `.ep` packages. Each build writes a
manifest containing:

- input hashes and approved plan revision;
- EDSL object paths;
- question IDs and answer schema;
- assigned participants or agent list;
- privacy disclosure text;
- expected response count and job count;
- exact preview, Humanize creation, delivery, status, and ingest commands;
- model and estimated-cost metadata when knowable.

`treffen` does not manage credentials and does not call paid models implicitly.
The calling agent uses `ep auth`, reviews each externally visible action with the
organizer, and invokes the returned `ep humanize` commands after approval.

Survey mode maps to a conventional EDSL Survey. Interview mode maps directly to
EDSL `QuestionInterview(question_text, interview_guide, max_turns)`. Humanize
supports adaptive text and voice interview presentation and returns the
conversation as the question answer in the Results package. `treffen` retains
that transcript and performs its own subsequent structured normalization.

Treffen must preserve EDSL's typed instrument capabilities rather than reducing
all elicitation to multiple choice and free text. Meeting-type templates may use
Humanize-supported `yes_no`, `multiple_choice_with_other`, `checkbox_with_other`,
`top_k`, `rank`, `numerical`, `linear_scale`, `likert_five`, `budget`, `matrix`,
`list`, `file_upload`, `compute`, and `interview` questions. The instrument model
also preserves EDSL question groups, answer piping, option piping, skip/stop/jump
rules, and generated per-option follow-ups. Type-specific constraints—numeric
bounds, rank length, selection limits, budget sum, matrix rows and columns, and
scale endpoint labels—are durable parts of the question definition.

The meeting template chooses types for their measurement properties:

- use `rank` for an ordering, not repeated independent ratings;
- use `budget` to force allocation across competing criteria;
- use `numerical` for factual estimates that can be compared as quantities;
- use `linear_scale` for confidence or readiness with labeled endpoints;
- use `checkbox_with_other` or `top_k` for bounded risk and blocker selection;
- use `matrix` only when common response options across rows reduce burden;
- use piping to make a follow-up refer to the respondent's prior answer;
- use branching to avoid asking irrelevant questions; and
- use `QuestionInterview` when the respondent should be probed adaptively, with
  a checklist and structured questions when comparable fields are still needed.

The supported Humanize CLI boundary includes `preview`, `create`, `status`,
`respondents`, `responses`, `agent-list`, `deliveries`, and `schedules`. Email
templates may use `{{ survey_name }}` and `{{ url }}`; Humanize expands `url` to
the recipient's unique tokenized link. Reminder filters should target response
status rather than resending to the full roster.

Tokenized respondent URLs and email addresses are secrets within the meeting
project: do not print them in normal status output, place them in participant-
facing exports, or commit them by default. A deliberate `collection links`
export is organizer-only.

## Synthesis rules

Model output is a proposal and must pass structural validation:

- every evidence ID exists and belongs to the selected synthesis run;
- cited evidence is compatible with the finding's privacy policy;
- counts recompute from unique eligible responses;
- quotations are exact or are labeled paraphrases;
- a consensus cannot coexist with unresolved counterevidence above threshold;
- a factual crux states a checkable proposition or estimate;
- low response coverage creates a `gap` and caps confidence;
- no participant-facing finding exposes organizer-private evidence.

Default confidence heuristics should be simple and visible, based on response
coverage, number of independent supporting responses, counterevidence, and
whether a finding depends on semantic interpretation. They are not statistical
confidence intervals and must not be presented as such.

## Meeting recommendation rules

Recommendations combine deterministic rules and reviewed findings:

- `cancel` or `async`: the outcome is already achieved, or a status sync has no
  approved exceptions or decisions requiring synchronous work;
- `shorten`: synchronous issues exist but fit comfortably below the scheduled
  duration;
- `split`: prerequisite factual work or a smaller stakeholder conversation must
  happen before the full group can progress;
- `hold`: unresolved values cruxes, coordination, creation, or relationship work
  benefits from synchronous interaction.

The recommendation always includes reasons and contrary evidence. It is advice,
not an automated calendar action.

## Validation and safety

`treffen validate` checks at least:

- unique participant and question IDs;
- a defined outcome and responsible owner where applicable;
- realistic instrument time budget;
- disclosure and privacy policy on every instrument;
- no collection execution guidance before plan approval;
- response source hashes and schema compatibility;
- finding evidence integrity and count accuracy;
- minimum-group anonymity rules;
- agenda duration equals or is below the proposed meeting duration;
- participant-facing artifacts contain only approved findings;
- stale approvals and downstream artifacts;
- decision/action ownership at close-out.

Destructive operations are out of the initial command surface. Rebuilds create a
new version; raw evidence is never overwritten. A later delete command should
require dry-run inventory and explicit ID confirmation.

## Suggested implementation shape

- Python 3.11+ package with a `treffen` console entry point.
- Standard library for state and validation where practical; Rich for
  `--human`; EDSL as the fielding integration dependency.
- Typed dataclasses or Pydantic models for durable schemas, with explicit schema
  versions and migrations.
- Semantic events plus content-addressed bulk artifacts.
- Atomic writes and a project lock around mutations.
- Meeting-type templates packaged as versioned YAML or JSON and loaded through
  one common interface.
- Markdown as the canonical editable narrative format; self-contained static
  HTML as a generated review/export format.
- No required local web server in v1. Static HTML should make findings and
  citations reviewable without adding another runtime or state surface.

## Acceptance scenarios

### Decision meeting

Given six participants choosing among vendors, mixed survey/interview input, and
two different migration estimates, the tool identifies the estimate as a
factual crux, drafts an async reconciliation message, allocates meeting time to
the remaining control-versus-speed values crux, and produces a decision record
with evidence and dissent.

### Retrospective

Given anonymous responses from six of eight participants, the tool clusters
themes with recomputed counts, blocks a distinctive quotation from the shared
pre-read, reports the two missing voices, and opens the agenda with the previous
retro's action status.

### Status sync

Given complete updates with no blockers, surprises, or requested decisions, the
tool produces an on-track digest and recommends cancelling the meeting. Given
one blocker, it recommends a shorter agenda containing only the blocker, its
owner, dependencies, and desired outcome.

### Stale approval

Given an approved agenda, ingesting a late participant response invalidates the
synthesis and agenda approval. Export to participants is blocked until findings
and design are rebuilt and re-approved.

## V1 release boundary

V1 is complete when all three launch meeting types can traverse the entire local
workflow with fixture Results packages, including approval invalidation,
privacy checks, static HTML/Markdown export, and recurring carry-forward.

Live integration is complete when a survey and one interview can be built,
fielded through the supported Expected Parrot path, delivered by a Humanize
respondent link or email, ingested, synthesized, and used to produce approved
meeting artifacts. Calendar integration, non-Humanize delivery channels,
organizer-blind anonymity, and recorder imports are explicitly later work.

## Open questions

1. **Humanize anonymity semantics.** EDSL exposes `anonymous` and
   `allow_resubmit` on the attached agent-list configuration, but the local
   client does not fully document what identity fields are removed from fetched
   Results. Verify this against the deployed server before mapping it to
   `anonymous-shared` or making a disclosure promise.
2. **Event granularity.** Should generated narrative edits be full versioned
   snapshots (simpler) or patch events (more compact but harder to inspect)? The
   recommendation is full snapshots referenced by hash.
3. **Anonymous threshold.** Is a default minimum group size of three sufficient,
   or should retros default to five? This changes the usefulness/privacy tradeoff.
4. **Late responses.** Should any late response automatically invalidate design
   approval, or may the organizer explicitly exclude it from the active synthesis
   while retaining it in raw evidence? The recommendation is explicit exclusion.
5. **Consultation representation.** Should the CLI store only distilled context
   facts and decisions, or optionally archive the organizer-agent consultation
   transcript? The recommendation is distilled state by default, transcript only
   on explicit import.
6. **Naming.** Confirm `treffen` as the executable and package name before public
   scaffolding; the English noun association is weaker than `zwill`/`zwicky`, but
   the meaning and repository name fit.
