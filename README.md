# treffen

**A conversational research workflow for meetings that start at the crux.**

<p align="center">
  <img src="docs/assets/treffen-package.png" width="900" alt="Five Expected Parrots preparing for a meeting around a table">
</p>

`treffen` is an agent-first CLI for preparing meetings before they happen. It
helps an organizer define the outcome a meeting must produce, collect focused
input from participants through Expected Parrot, synthesize the responses into
traceable findings, and allocate meeting time to what genuinely requires
discussion.

> We don't record meetings. We cause better ones.

**[Read the design overview](https://expectedparrot.github.io/treffen/)**

## Status

Treffen is in its design and initial implementation phase. [SPEC.md](SPEC.md)
defines the proposed v1 contract; [brief.md](brief.md) contains the product
brief. The current package installs a small discovery CLI while the workflow is
being implemented.

## Intended workflow

```text
consult → elicit → synthesize → design → close out
```

- **Consult:** turn the organizer's meeting description into an explicit outcome
  and approved elicitation plan.
- **Elicit:** field short surveys or adaptive interviews through Expected Parrot
  Humanize, using personal links, email, or private QR codes.
- **Synthesize:** identify consensus, factual gaps, values cruxes, themes,
  exceptions, and missing voices with response-level evidence.
- **Design:** produce a time-boxed agenda, pre-read, async fix-its, and an honest
  recommendation to hold, shorten, split, or cancel.
- **Close out:** capture the decision, dissent, owners, and lessons for the next
  meeting.

The first supported meeting types will be decision meetings, retrospectives,
and status syncs.

## Agent inputs: granular commands and JSON bundles

The v1 design supports both small composable commands and atomic JSON input.
Agents can initialize or revise a complete meeting without making one tool call
per field, then use granular commands for consultation and corrections:

```bash
treffen schema validate examples/vendor-decision/meeting.json
treffen init vendor-decision --input examples/vendor-decision/meeting.json
treffen -C vendor-decision apply \
  --input examples/vendor-decision/instruments.json

# A precise later edit remains a small command:
treffen -C vendor-decision participant update marco --attendance expected
```

See the complete [meeting bundle](examples/vendor-decision/meeting.json),
[typed instrument bundle](examples/vendor-decision/instruments.json), and
[worked tutorial](https://expectedparrot.github.io/treffen/#tutorial). The
bundled examples describe the target v1 interface; the implementation is still
in progress.

## Install the development package

```bash
git clone https://github.com/expectedparrot/treffen.git
cd treffen
python -m pip install -e ".[dev]"

treffen --help
treffen guide
```

Commands emit a versioned JSON envelope by default. Add `--human` for readable
output:

```bash
treffen --human guide
```

## Development

```bash
python -m pip install -e ".[dev]"
ruff check treffen tests
pytest -q
```

## License

[MIT](LICENSE) © 2026 Expected Parrot, Inc.
