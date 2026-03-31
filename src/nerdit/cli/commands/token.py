"""nerdit token — Display the current authentication token."""

from __future__ import annotations

from nerdit.cli.display import console
from nerdit.config.settings import load_settings


def token() -> None:
    """Display the current authentication token."""
    settings = load_settings()

    auth_token = settings.daemon.auth_token
    if settings.client.remote_host:
        auth_token = settings.client.auth_token

    if auth_token:
        console.print(auth_token)
    else:
        console.print("[yellow]No authentication token configured.[/yellow]")
