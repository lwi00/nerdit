"""nerdit logs — Stream job logs."""

from __future__ import annotations

import asyncio

import typer

from nerdit.cli.display import console, display_logs


def logs(
    job_id: str = typer.Argument(..., help="Job ID"),
    follow: bool = typer.Option(False, "--follow", "-f", help="Follow logs continuously"),
) -> None:
    """Display logs for a job."""
    asyncio.run(_logs_async(job_id, follow))


async def _logs_async(job_id: str, follow: bool) -> None:
    from nerdit.cli.client import get_configured_client

    client = get_configured_client()

    try:
        if not follow:
            entries = await client.get_logs(job_id, since_id=0)
            if entries:
                display_logs(entries)
            else:
                console.print("[dim]No logs available[/dim]")
            return

        # Follow mode: use SSE stream
        try:
            async for event in client.stream_logs(job_id):
                if event["event"] == "log":
                    display_logs([event["data"]])
                elif event["event"] == "done":
                    status = event["data"]["status"]
                    console.print(f"\n[bold]Job finished: {status}[/bold]")
                    break
        except ImportError:
            # Fallback to polling if httpx-sse not installed
            await _follow_polling(client, job_id)

    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)


async def _follow_polling(client, job_id: str) -> None:
    """Fallback follow mode using polling (v0.1 behavior)."""
    since_id = 0
    while True:
        entries = await client.get_logs(job_id, since_id=since_id)
        if entries:
            display_logs(entries)
            since_id = entries[-1]["id"]

        job = await client.get_job(job_id)
        if job["status"] in ("completed", "failed", "cancelled"):
            entries = await client.get_logs(job_id, since_id=since_id)
            if entries:
                display_logs(entries)
            console.print(f"\n[bold]Job finished: {job['status']}[/bold]")
            break

        await asyncio.sleep(1.0)
