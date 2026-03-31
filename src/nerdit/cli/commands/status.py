"""nerdit status — Display GPU and job status."""

from __future__ import annotations

import asyncio

import typer

from nerdit.cli.display import console, display_gpu_table, display_job_table


def status() -> None:
    """Display GPU and job status."""
    asyncio.run(_status_async())


async def _status_async() -> None:
    from nerdit.cli.client import get_configured_client

    client = get_configured_client()
    try:
        gpus = await client.list_gpus()
        jobs = await client.list_jobs()

        if gpus:
            display_gpu_table(gpus)
        else:
            console.print(
                "[yellow]No GPU detected. Jobs requiring GPUs will stay pending.[/yellow]"
            )
        console.print()
        if jobs:
            display_job_table(jobs)
        else:
            console.print("[dim]No jobs[/dim]")
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        console.print("[dim]Is the daemon running? (nerdit init)[/dim]")
        raise typer.Exit(1)
