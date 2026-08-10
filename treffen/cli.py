"""Initial Treffen command-line surface."""

from __future__ import annotations

import json
from typing import Any

import click

from . import __version__


def emit(command: str, data: dict[str, Any], *, human: bool) -> None:
    if human:
        click.echo(data.get("message", json.dumps(data, indent=2)))
        return
    click.echo(
        json.dumps(
            {
                "schema_version": "1.0",
                "command": command,
                "status": "ok",
                "data": data,
                "artifacts": [],
                "warnings": [],
                "errors": [],
                "next_steps": [],
            }
        )
    )


@click.group(invoke_without_command=True)
@click.option("--human", "-H", is_flag=True, help="Render output for a person instead of emitting JSON.")
@click.version_option(__version__, prog_name="treffen")
@click.pass_context
def cli(ctx: click.Context, human: bool) -> None:
    """Prepare meetings before they happen."""
    ctx.ensure_object(dict)
    ctx.obj["human"] = human
    if ctx.invoked_subcommand is None:
        emit(
            "treffen",
            {
                "message": "Treffen prepares meetings before they happen. Run `treffen guide` to see the workflow.",
                "commands": ["guide", "version"],
            },
            human=human,
        )


@cli.command()
@click.pass_context
def guide(ctx: click.Context) -> None:
    """Show the planned meeting-preparation workflow."""
    emit(
        "treffen guide",
        {
            "message": "Consult → elicit → synthesize → design → close out. The implementation is in its design phase.",
            "phases": ["consult", "elicit", "synthesize", "design", "close_out"],
            "implementation_status": "design",
            "spec": "SPEC.md",
        },
        human=ctx.obj["human"],
    )


@cli.command()
@click.pass_context
def version(ctx: click.Context) -> None:
    """Show the installed Treffen version."""
    emit("treffen version", {"version": __version__, "message": __version__}, human=ctx.obj["human"])


def main() -> None:
    cli(obj={})
