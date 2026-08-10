# Feature Brief: Meeting Prep Agent

**Status:** Draft for review · **Purpose:** Align on features before writing a technical spec

---

## One-liner

A conversational research agent that helps a meeting organizer figure out what information their meeting needs, collects it from participants ahead of time, and turns the responses into a meeting designed around what actually requires discussion.

## Positioning

Meeting tools today work downstream of the meeting — recording, transcribing, summarizing whatever happened. This tool works upstream, where the leverage is. Most meeting time is spent doing what should have happened beforehand: establishing context, discovering that disagreement exists, forming opinions on the spot. This tool moves that work before the meeting, so the meeting starts where meetings usually end.

**We don't record meetings. We cause better ones.**

The unit of value is a single meeting, and the user is its organizer. Anyone can pick it up for one meeting tomorrow and get the full benefit.

## The core loop

```
consult  →  elicit  →  synthesize  →  design the meeting  →  close out

```

### 1. Consultation: a research partner for the organizer

The organizer describes the meeting in plain language: "Choosing between three analytics vendors Thursday — we've punted on this twice and I want to actually decide." The agent works like a good research consultant. It asks what outcome the meeting must produce, who's coming, what's contested, what the organizer knows versus suspects. Then it proposes an elicitation plan:

> "Sounds like the real question is build-vs-buy, and you suspect Alice and Chen disagree on migration effort. I'd ask everyone three things privately: their current lean and why, what would change their mind, and their estimate of the migration — that last one because I think you have a hidden factual disagreement. For Priya, who you mentioned may miss the meeting, I'd do a short interview now so her budget constraints are in the room even if she isn't."

The organizer pushes back, refines, approves. The consultation frequently improves the meeting itself, not just the prep: the agent might suggest a shorter slot, a different attendee list, a sequencing change ("your two leads are describing different projects — have them converge before the group kickoff"), or that the whole thing works better as an email. It will also flag when pre-work is a poor fit — some meetings, like negotiations, change character when positions get written down early, and the agent says so.

### 2. Elicitation: the right ask, at the right depth, for each person

The agent generates the questions or interview guide from the approved plan. Collection runs on **Expected Parrot**, which creates and administers the surveys (shareable web link or email) and collects responses. Two modes, mixable within a single meeting:

- **Survey** — a short structured form, designed to take under five minutes. Right for peripheral attendees and simple inputs like rankings and status updates.
- **AI interview** — a brief adaptive conversation for the people at the center of the question. A good interview doesn't just collect opinions; it helps participants *form* them — "what would change your mind?", "what are you assuming?" — so everyone arrives having actually thought. Transcripts are distilled into the same structured shape as survey answers, so both modes feed one synthesis.

Along the way the agent tracks who has responded, drafts reminders for the organizer to send, and supports collecting from invitees whether or not they are expected to attend. Pre-meeting attendance is only an expectation; actual attendance is recorded afterward. Input from people not expected in the room is a first-class feature, because the missing stakeholder is so often why decisions punt.

Every request tells respondents exactly how their input will be used: attributed, anonymous, or private to the organizer. For anonymous collection (retros especially), the agent checks responses for de-anonymizing detail and generalizes phrasing before anything is shared — anonymity that leaks once is dead forever.

### 3. Synthesis: from responses to findings

Expected Parrot's response analysis plus the agent's synthesis pass turn the raw responses into **findings**, each traceable back to the responses that support it:

- **Consensus** — what everyone already agrees on, compressed into a 30-second confirmation or moved to the pre-read.
- **Cruxes** — the genuine disagreements worth discussion time. Critically, the agent separates *factual* disagreements (people hold different information — "Alice thinks migration is 2 weeks, Chen says 6") from *values* disagreements (people weight things differently — control vs. speed). Factual gaps get resolved asynchronously before the meeting; values cruxes become the meeting.
- **Themes** — free-text responses clustered with counts ("'unclear priorities' — 4 of 6 mentioned"), which is what lets quiet voices carry the same weight as loud ones.
- **Exceptions** — the items that clear a "needs discussion" bar, with everything on-track filtered into a digest.
- **Gaps** — missing voices and dodged questions, reported honestly: "low signal this week — 3 of 8 responded" rather than confident synthesis over thin input.

### 4. Meeting design: an agenda that starts at the crux

From the findings, the agent drafts the actual meeting — and everything here goes through organizer review before anyone sees it:

- **A time-allocated agenda** where minutes follow disagreement: consensus gets seconds, cruxes get the bulk, and each item cites the responses behind it, so "Alice and Chen disagree on build-vs-buy" is a click away from what they actually said.
- **Pre-meeting fix-its** — drafted messages that resolve factual gaps async ("here's a note to Alice and Chen to reconcile the migration estimate before Thursday"), chase the missing budget owner, or circulate a correction.
- **A participant pre-read** that establishes shared context, so the meeting opens on the discussion rather than the recap.
- **A right-sizing recommendation** when the findings warrant it: shorten the 30-minute sync to 15, or cancel it and send the digest — presented as a headline option, because a cancelled meeting that didn't need to happen is the tool at its best.

### 5. Close-out: capture the decision, seed the next meeting

After the meeting, the organizer can paste in a transcript or notes, and the agent:

- Writes a **decision record** — options considered, positions held, the crux, what was decided, dissent noted, owner assigned. Six months later, "why did we choose Stripe?" is a lookup, not archaeology.
- **Reconciles** the meeting against the pre-work: did it resolve the cruxes? What came up that the elicitation missed? That feedback makes the organizer's next consultation sharper.
- For recurring meetings, **carries forward** open items and action items as seeds for the next instance — so the next retro opens with "last time's action items: two done, one not," and themes that keep recurring get named as the systemic issues they are.

## Launch meeting types

Three types at launch, chosen because they exercise the three core synthesis patterns and cover the highest-frequency, highest-payoff meetings:


| Type                 | Pattern           | What pre-work does to the meeting                                                                                                                                     |
| -------------------- | ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Decision meeting** | Map disagreement  | Stances and reasoning collected privately; factual gaps resolved async; the meeting is 30 focused minutes on the values crux, ending in a decision that gets logged.  |
| **Retrospective**    | Cluster themes    | Anonymous input clustered with counts; the meeting discusses the top themes instead of going around the room; last retro's action items open the session with status. |
| **Status sync**      | Filter exceptions | Updates collected async; on-track items become a digest; the meeting covers only blockers and surprises — or gets shortened or cancelled.                             |


Meeting types are declarative — elicitation seeds, synthesis pattern, attribution policy, agenda shape — so the next wave (kickoff, postmortem, critique, brainstorm, prioritization) is configuration on the same machinery.

## What good looks like

- Organizers report meetings starting "where they used to end" — shared context assumed, discussion immediate.
- A visible fraction of status syncs get shortened or cancelled.
- Decision meetings end in decisions; punted decisions stop reappearing on next week's calendar.
- Pre-work stays light — under 5 minutes for surveys, under 10 for interviews — and response rates hold up across repeated instances of recurring meetings.
- Findings and agendas visibly reflect the whole room, not just its loudest members.
- Organizers keep the decision records, evidence the artifacts have value beyond the meeting itself.

## Open questions for the spec

1. **Interface** — CLI-first, or CLI plus a minimal local web view for reviewing findings and agendas? (Findings review may strain a terminal.)
2. **Interview mode** — does Expected Parrot's infrastructure cover the adaptive interview end to end, or does the interview experience need a thin layer on top?
3. **Distribution** — email and web links via Expected Parrot only, or organizer-copyable links for Slack and other channels in v1?
4. **Close-out inputs** — paste/upload only, or direct import from common recorder formats?
5. **State** — local files per meeting (inspectable, portable) versus a lightweight store, and exactly what persists between instances of a recurring meeting.
6. **Anonymity handling** — where the de-anonymization check runs, and whether flagged respondents get a chance to rephrase.
