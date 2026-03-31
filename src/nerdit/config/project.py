"""nerdit.toml project configuration — declarative job description."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from pydantic import BaseModel

PROJECT_CONFIG_NAME = "nerdit.toml"


class RunConfig(BaseModel):
    """Job execution defaults from the ``[run]`` section of ``nerdit.toml``."""

    script: str | None = None
    gpus: int | None = None
    priority: int | None = None
    image: str | None = None
    tags: list[str] | None = None


class SchedulingConfig(BaseModel):
    """Scheduling constraints from the ``[scheduling]`` section of ``nerdit.toml``."""

    time_window: str | None = None  # "HH:MM-HH:MM"
    max_runtime: str | None = None  # "12h", "30m", etc.
    preemptible: bool = False


class ProjectConfig(BaseModel):
    """Parsed ``nerdit.toml`` project-level configuration."""

    run: RunConfig | None = None
    data: dict[str, str] | None = None
    scheduling: SchedulingConfig | None = None


def find_project_config(start: Path | None = None) -> Path | None:
    """Walk up from *start* (default: cwd) looking for nerdit.toml."""
    current = (start or Path.cwd()).resolve()
    while True:
        candidate = current / PROJECT_CONFIG_NAME
        if candidate.is_file():
            return candidate
        parent = current.parent
        if parent == current:
            return None
        current = parent


def load_project_config(path: Path | None = None) -> ProjectConfig | None:
    """Load and parse a nerdit.toml file.

    If *path* is None, searches upward from cwd.  Returns None if no file found.
    """
    if path is None:
        path = find_project_config()
    if path is None or not path.is_file():
        return None
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return ProjectConfig(
        run=RunConfig(**data["run"]) if "run" in data else None,
        data=data.get("data"),
        scheduling=SchedulingConfig(**data["scheduling"]) if "scheduling" in data else None,
    )


def parse_mount_spec(spec: str) -> tuple[str, str]:
    """Parse a single mount spec ``"host_path:container_path"``."""
    if ":" not in spec:
        raise ValueError(f"Format de montage invalide (manque ':'): {spec}")
    parts = spec.split(":", 1)
    host, container = parts[0].strip(), parts[1].strip()
    if not host or not container:
        raise ValueError(f"Chemin vide dans le montage: {spec}")
    if not container.startswith("/"):
        raise ValueError(f"Le chemin conteneur doit être absolu: {container}")
    return host, container


def parse_data_mounts(data: dict[str, str] | None) -> dict[str, str]:
    """Convert a ``[data]`` dict from nerdit.toml to ``{host: container}``."""
    if not data:
        return {}
    result: dict[str, str] = {}
    for _name, spec in data.items():
        host, container = parse_mount_spec(spec)
        result[host] = container
    return result


def resolve_job_id_template(volumes: dict[str, str], job_id: str) -> dict[str, str]:
    """Replace ``{{job_id}}`` placeholders in volume paths."""
    return {
        k.replace("{{job_id}}", job_id): v.replace("{{job_id}}", job_id) for k, v in volumes.items()
    }


def parse_data_flags(flags: list[str]) -> dict[str, str]:
    """Parse ``--data`` CLI flags (``host:container``) into a volumes dict."""
    result: dict[str, str] = {}
    for flag in flags:
        host, container = parse_mount_spec(flag)
        result[host] = container
    return result


# --- Duration & time-window parsing ---

_DURATION_RE = re.compile(r"^(\d+)\s*(s|m|h|d)$", re.IGNORECASE)


def parse_duration(value: str) -> int:
    """Parse a human-readable duration string to seconds.

    Supported formats: ``"30s"``, ``"45m"``, ``"12h"``, ``"2d"``.
    Returns total seconds.
    """
    m = _DURATION_RE.match(value.strip())
    if not m:
        raise ValueError(f"Format de durée invalide: '{value}'. Exemples: '30m', '12h', '2d'")
    amount = int(m.group(1))
    unit = m.group(2).lower()
    multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    return amount * multipliers[unit]


_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def parse_time_window(value: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """Parse ``"HH:MM-HH:MM"`` into ``((start_h, start_m), (end_h, end_m))``.

    Handles overnight windows (e.g. ``"22:00-06:00"``).
    """
    parts = value.split("-")
    if len(parts) != 2:
        raise ValueError(f"Format time_window invalide: '{value}'. Attendu: 'HH:MM-HH:MM'")
    start_m = _TIME_RE.match(parts[0].strip())
    end_m = _TIME_RE.match(parts[1].strip())
    if not start_m or not end_m:
        raise ValueError(f"Format time_window invalide: '{value}'. Attendu: 'HH:MM-HH:MM'")
    sh, sm = int(start_m.group(1)), int(start_m.group(2))
    eh, em = int(end_m.group(1)), int(end_m.group(2))
    if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59):
        raise ValueError(f"Heures invalides dans time_window: '{value}'")
    return (sh, sm), (eh, em)


def is_within_time_window(window: str, hour: int, minute: int) -> bool:
    """Check whether ``hour:minute`` falls within the given time window.

    Handles overnight windows (e.g. ``"22:00-06:00"`` spans midnight).
    """
    (sh, sm), (eh, em) = parse_time_window(window)
    start = sh * 60 + sm
    end = eh * 60 + em
    now = hour * 60 + minute
    if start <= end:
        # Same-day window: e.g. "09:00-17:00"
        return start <= now < end
    else:
        # Overnight window: e.g. "22:00-06:00"
        return now >= start or now < end
