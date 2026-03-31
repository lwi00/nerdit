"""Rich display formatters for CLI output."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

console = Console()


def display_gpu_table(gpus: list[dict]) -> None:
    """Display a Rich table of GPU information."""
    table = Table(title="GPUs")
    table.add_column("ID", style="dim", max_width=16)
    table.add_column("Name", style="cyan")
    table.add_column("Memory", justify="right")
    table.add_column("Status", style="bold")
    table.add_column("Util %", justify="right")
    table.add_column("Temp °C", justify="right")

    for gpu in gpus:
        status_style = {
            "idle": "green",
            "busy": "yellow",
            "error": "red",
            "offline": "dim",
        }.get(gpu["status"], "")

        raw_util = gpu.get("utilization_percent")
        util = str(raw_util) if raw_util is not None else "-"
        raw_temp = gpu.get("temperature_c")
        temp = str(raw_temp) if raw_temp is not None else "-"

        table.add_row(
            gpu["id"][:12] + "...",
            gpu["name"],
            f"{gpu['memory_mb']} MB",
            f"[{status_style}]{gpu['status']}[/{status_style}]",
            util,
            temp,
        )

    console.print(table)


def display_job_table(jobs: list[dict]) -> None:
    """Display a Rich table of jobs."""
    table = Table(title="Jobs")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Status", style="bold")
    table.add_column("GPUs", justify="right")
    table.add_column("Priority", justify="right")
    table.add_column("Created")

    for job in jobs:
        status_style = {
            "pending": "yellow",
            "scheduled": "blue",
            "running": "green",
            "completed": "green bold",
            "failed": "red",
            "cancelled": "dim",
            "retrying": "magenta",
        }.get(job["status"], "")

        name = job.get("name") or job.get("script_path", "").split("/")[-1]

        table.add_row(
            job["id"][:12],
            name,
            f"[{status_style}]{job['status']}[/{status_style}]",
            str(job["gpu_count"]),
            str(job["priority"]),
            job.get("created_at", "")[:19],
        )

    console.print(table)


def display_job_submitted(job: dict) -> None:
    """Display a submitted job confirmation."""
    console.print(f"[green]Job submitted:[/green] {job['id']}")
    console.print(f"  Script: {job['script_path']}")
    console.print(f"  GPUs:   {job['gpu_count']}")
    console.print(f"  Status: {job['status']}")


def display_logs(logs: list[dict]) -> None:
    """Display log entries."""
    for log in logs:
        stream = log.get("stream", "stdout")
        message = log.get("message", "")
        ts = log.get("timestamp", "")[:19]

        if stream == "stderr":
            console.print(f"[dim]{ts}[/dim] [red]{message}[/red]")
        elif stream == "system":
            console.print(f"[dim]{ts}[/dim] [blue]{message}[/blue]")
        else:
            console.print(f"[dim]{ts}[/dim] {message}")
