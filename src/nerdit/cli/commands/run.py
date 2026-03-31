"""nerdit run — Submit a job to the scheduler."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer

from nerdit.cli.display import console, display_job_submitted


def run(
    script: Optional[str] = typer.Argument(None, help="Python script to run"),
    gpus: Optional[int] = typer.Option(None, "--gpus", "-g", help="Number of GPUs required"),
    priority: Optional[int] = typer.Option(None, "--priority", "-p", help="Priority (1-10)"),
    image: Optional[str] = typer.Option(None, "--image", "-i", help="Docker image to use"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Job name"),
    data: Optional[list[str]] = typer.Option(
        None, "--data", "-d", help="Data mount host:container"
    ),
    tag: Optional[list[str]] = typer.Option(None, "--tag", "-t", help="Job tag (repeatable)"),
) -> None:
    """Submit a job to the scheduler."""
    asyncio.run(_run_async(script, gpus, priority, image, name, data, tag))


async def _run_async(
    script: str | None,
    gpus: int | None,
    priority: int | None,
    image: str | None,
    name: str | None,
    data: list[str] | None,
    tag: list[str] | None,
) -> None:
    """Build effective job parameters by merging CLI flags over nerdit.toml defaults."""
    from nerdit.cli.client import get_configured_client
    from nerdit.config.project import (
        load_project_config,
        parse_data_flags,
        parse_data_mounts,
    )
    from nerdit.config.settings import load_settings

    # Load nerdit.toml defaults
    project = load_project_config()
    if project:
        console.print("[dim]nerdit.toml found[/dim]")

    # Merge: CLI flags override nerdit.toml [run] defaults
    run_cfg = project.run if project and project.run else None
    sched_cfg = project.scheduling if project and project.scheduling else None

    effective_script = script or (run_cfg.script if run_cfg else None)
    if not effective_script:
        console.print("[red]No script specified (argument or nerdit.toml [run].script)[/red]")
        raise typer.Exit(1)

    effective_gpus = gpus if gpus is not None else (run_cfg.gpus if run_cfg else None) or 1
    effective_priority = (
        priority if priority is not None else (run_cfg.priority if run_cfg else None) or 5
    )
    effective_image = image or (run_cfg.image if run_cfg else None)

    # Build tags: toml [run].tags + --tag CLI flags
    effective_tags: list[str] = []
    if run_cfg and run_cfg.tags:
        effective_tags.extend(run_cfg.tags)
    if tag:
        for t in tag:
            if t not in effective_tags:
                effective_tags.append(t)

    # Scheduling fields from toml [scheduling]
    effective_time_window = sched_cfg.time_window if sched_cfg else None
    effective_max_runtime = sched_cfg.max_runtime if sched_cfg else None
    effective_preemptible = sched_cfg.preemptible if sched_cfg else False

    # Build volumes: start with toml [data] mounts, overlay --data flags
    volumes: dict[str, str] = {}
    if project and project.data:
        volumes.update(parse_data_mounts(project.data))
    if data:
        volumes.update(parse_data_flags(data))

    # Resolve script to absolute path
    script_path = str(Path(effective_script).resolve())

    if not Path(script_path).exists():
        console.print(f"[red]File not found:[/red] {script_path}")
        raise typer.Exit(1)

    settings = load_settings()
    client = get_configured_client()

    # Warn about remote mount paths
    if settings.client.remote_host and volumes:
        console.print("[yellow]Remote mode: mount paths reference the remote server.[/yellow]")

    try:
        if settings.client.remote_host:
            # Remote mode: create ZIP archive and upload
            from nerdit.cli.upload import (
                check_upload_size,
                create_script_zip,
                warn_large_upload,
            )

            console.print("[dim]Remote mode — creating archive...[/dim]")
            zip_bytes, script_name = create_script_zip(script_path)

            check_upload_size(zip_bytes)

            warning = warn_large_upload(zip_bytes)
            if warning:
                console.print(f"[yellow]{warning}[/yellow]")

            size_mb = len(zip_bytes) / (1024 * 1024)
            console.print(f"[dim]Uploading archive ({size_mb:.1f} MB)...[/dim]")

            job = await client.upload_job(
                zip_bytes,
                script_name,
                name=name,
                gpu_count=effective_gpus,
                priority=effective_priority,
                image=effective_image,
                volumes=volumes or None,
                tags=effective_tags or None,
                preemptible=effective_preemptible,
                max_runtime=effective_max_runtime,
                time_window=effective_time_window,
            )
        else:
            # Local mode: existing path-based job creation
            job = await client.create_job(
                script_path=script_path,
                name=name,
                gpu_count=effective_gpus,
                priority=effective_priority,
                image=effective_image,
                volumes=volumes or None,
                tags=effective_tags or None,
                preemptible=effective_preemptible,
                max_runtime=effective_max_runtime,
                time_window=effective_time_window,
            )
        display_job_submitted(job)
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        console.print("[dim]Is the daemon running? (nerdit init)[/dim]")
        raise typer.Exit(1)
