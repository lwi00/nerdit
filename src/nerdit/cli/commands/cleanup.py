"""nerdit cleanup — Force-stop all running jobs."""

from __future__ import annotations

import asyncio

import typer

from nerdit.cli.display import console


def cleanup() -> None:
    """Force-stop all jobs and release resources."""
    asyncio.run(_cleanup_async())


async def _cleanup_async() -> None:
    from nerdit.cli.client import get_configured_client

    client = get_configured_client()
    try:
        result = await client.cleanup()
        count = result.get("stopped", 0)
        if count > 0:
            console.print(f"[green]{count} job(s) stopped[/green]")
        else:
            console.print("[dim]No running jobs to stop[/dim]")
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)
