"""nerdit init — Generate project configuration."""

from __future__ import annotations

from pathlib import Path

import typer

from nerdit.cli.display import console

NERDIT_TOML_TEMPLATE = """\
# nerdit.toml — Project configuration for Nerdit
# Place this file at the root of your project.
# `nerdit run` with no arguments will use these defaults.

[run]
# script = "train.py"
# gpus = 1
# priority = 5
# image = "nerdit-runtime:0.1"
# tags = ["render", "nightly"]

[scheduling]
# time_window = "22:00-06:00"    # job starts only within this window
# max_runtime = "12h"            # auto-kill after this duration
# preemptible = false            # mark job as interruptible (future use)

[data]
# Data mounts: name = "host_path:container_path"
# dataset = "/data/imagenet:/data"
# output = "/results/{{job_id}}:/output"
"""


def init(
    project: bool = typer.Option(
        False, "--project", help="Generate a nerdit.toml in the current directory"
    ),
) -> None:
    """Initialize a nerdit.toml project configuration."""
    if project:
        _generate_project_config()
    else:
        console.print(
            "Use [cyan]nerdit init --project[/cyan] to generate a nerdit.toml template.\n"
            "To start a daemon, install the full nerdit engine on your GPU server."
        )


def _generate_project_config() -> None:
    """Write a nerdit.toml template to cwd."""
    target = Path.cwd() / "nerdit.toml"
    if target.exists():
        console.print(f"[yellow]nerdit.toml already exists:[/yellow] {target}")
        return
    target.write_text(NERDIT_TOML_TEMPLATE)
    console.print(f"[green]nerdit.toml created:[/green] {target}")
