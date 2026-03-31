"""nerdit stop — Stop a running job."""

from __future__ import annotations

import asyncio

import typer

from nerdit.cli.display import console


def stop(
    job_id: str = typer.Argument(..., help="Job ID to stop"),
) -> None:
    """Stop a running job."""
    asyncio.run(_stop_async(job_id))


async def _stop_async(job_id: str) -> None:
    from nerdit.cli.client import get_configured_client

    client = get_configured_client()
    try:
        result = await client.stop_job(job_id)
        if result.get("stopped"):
            console.print(f"[green]Job {job_id} stopped[/green]")
        else:
            console.print(f"[yellow]Job {job_id} could not be stopped[/yellow]")
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)
