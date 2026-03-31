"""Pydantic Settings for Nerdit configuration."""

from __future__ import annotations

import secrets
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from nerdit.config.defaults import (
    DEFAULT_CACHE_DIR,
    DEFAULT_DATA_DIR,
    DEFAULT_GPU_TEMP_CRITICAL,
    DEFAULT_GPU_TEMP_WARNING,
    DEFAULT_HOST,
    DEFAULT_IMAGE,
    DEFAULT_LOG_LEVEL,
    DEFAULT_MAX_CONCURRENT_JOBS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_MAX_UPLOAD_BYTES,
    DEFAULT_MONITOR_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_PRIORITY,
    DEFAULT_RUNTIME,
    DEFAULT_TIMEOUT,
    DEFAULT_UPLOAD_DIR,
)


class DaemonSettings(BaseModel):
    """Settings for the nerditd HTTP server."""

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    pid_file: str = "~/.nerdit/nerditd.pid"
    auth_token: str | None = None
    upload_dir: str = str(DEFAULT_UPLOAD_DIR)
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES


class SchedulerSettings(BaseModel):
    """Settings for the job scheduler defaults."""

    default_priority: int = DEFAULT_PRIORITY
    max_concurrent_jobs: int = DEFAULT_MAX_CONCURRENT_JOBS
    default_timeout: int = DEFAULT_TIMEOUT
    default_max_retries: int = DEFAULT_MAX_RETRIES


class ContainerSettings(BaseModel):
    """Settings for container runtime behavior."""

    runtime: str = DEFAULT_RUNTIME
    default_image: str = DEFAULT_IMAGE
    cache_dir: str = DEFAULT_CACHE_DIR
    mount_workdir: bool = True


class MonitorSettings(BaseModel):
    """Settings for the GPU resource monitor."""

    interval_seconds: int = DEFAULT_MONITOR_INTERVAL
    gpu_temp_warning: int = DEFAULT_GPU_TEMP_WARNING
    gpu_temp_critical: int = DEFAULT_GPU_TEMP_CRITICAL
    auto_repair: bool = True


class ClientSettings(BaseModel):
    """Settings for remote daemon connection (CLI side)."""

    remote_host: str | None = None
    remote_port: int = DEFAULT_PORT
    auth_token: str | None = None


class NerditSettings(BaseModel):
    """Root settings model loaded from ``~/.nerdit/config.toml``."""

    data_dir: str = str(DEFAULT_DATA_DIR)
    log_level: Literal["debug", "info", "warning", "error", "critical"] = DEFAULT_LOG_LEVEL
    daemon: DaemonSettings = DaemonSettings()
    scheduler: SchedulerSettings = SchedulerSettings()
    containers: ContainerSettings = ContainerSettings()
    monitor: MonitorSettings = MonitorSettings()
    client: ClientSettings = ClientSettings()


def generate_auth_token() -> str:
    """Generate a secure auth token (43 chars, URL-safe base64)."""
    return secrets.token_urlsafe(32)


def get_client_config(
    config_path: Path | None = None,
) -> tuple[str, int, str | None]:
    """Return (host, port, token) from client config, falling back to localhost."""
    settings = load_settings(config_path)
    if settings.client.remote_host:
        return (
            settings.client.remote_host,
            settings.client.remote_port,
            settings.client.auth_token,
        )
    return (DEFAULT_HOST, DEFAULT_PORT, settings.daemon.auth_token)


def load_settings(config_path: Path | None = None) -> NerditSettings:
    """Load settings from TOML config file, falling back to defaults."""
    if config_path is None:
        config_path = Path("~/.nerdit/config.toml").expanduser()

    if not config_path.exists():
        return NerditSettings()

    with open(config_path, "rb") as f:
        data = tomllib.load(f)

    # Map top-level [nerdit] section
    nerdit_data = data.get("nerdit", {})
    settings_dict: dict = {}
    if "data_dir" in nerdit_data:
        settings_dict["data_dir"] = nerdit_data["data_dir"]
    if "log_level" in nerdit_data:
        settings_dict["log_level"] = nerdit_data["log_level"]

    # Map subsections
    if "daemon" in data:
        settings_dict["daemon"] = data["daemon"]
    if "scheduler" in data:
        settings_dict["scheduler"] = data["scheduler"]
    if "containers" in data:
        settings_dict["containers"] = data["containers"]
    if "monitor" in data:
        settings_dict["monitor"] = data["monitor"]
    if "client" in data:
        settings_dict["client"] = data["client"]

    return NerditSettings(**settings_dict)
