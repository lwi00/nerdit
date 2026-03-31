"""nerdit check-deps — Check and optionally install system dependencies."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import typer
from rich.table import Table

from nerdit.cli.display import console

# ---------------------------------------------------------------------------
# Check functions — each returns (ok, detail_string)
# ---------------------------------------------------------------------------

_LIB_DIRS = ["/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/lib"]


def _check_python() -> tuple[bool, str]:
    """Check Python >= 3.11."""
    major, minor, micro = sys.version_info[0], sys.version_info[1], sys.version_info[2]
    ver = f"{major}.{minor}.{micro}"
    if major >= 3 and minor >= 11:
        return True, ver
    return False, f"{ver} (need >=3.11)"


def _check_nvidia_driver() -> tuple[bool, str]:
    """Check NVIDIA driver via nvidia-smi."""
    if shutil.which("nvidia-smi") is None:
        return False, "nvidia-smi not found"
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, "nvidia-smi failed"
        driver_ver = result.stdout.strip().splitlines()[0]
        major = int(driver_ver.split(".")[0])
        if major >= 535:
            return True, driver_ver
        return False, f"{driver_ver} (need >=535)"
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError, IndexError):
        return False, "nvidia-smi error"


def _check_nvidia_lib() -> tuple[bool, str]:
    """Check libnvidia-ml.so.1 on the host."""
    for d in _LIB_DIRS:
        p = Path(d) / "libnvidia-ml.so.1"
        if p.exists():
            return True, str(p)
    return False, "not found"


def _check_docker() -> tuple[bool, str]:
    """Check Docker Engine is running."""
    if shutil.which("docker") is None:
        return False, "docker not found"
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, "not running or no permission"
        ver_result = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        ver = ver_result.stdout.strip() if ver_result.returncode == 0 else "unknown"
        return True, ver
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False, "error"


def _check_nvidia_toolkit() -> tuple[bool, str]:
    """Check NVIDIA Container Toolkit in Docker runtimes."""
    # If Docker CLI itself is not available, skip this check.
    if shutil.which("docker") is None:
        return False, "skipped (Docker not installed)"
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{json .Runtimes}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            detail = "skipped (docker info failed; is Docker running / do you have permission?)"
            if result.stderr:
                stderr = result.stderr.strip()
                if stderr:
                    detail = f"{detail}: {stderr}"
            return False, detail
        if "nvidia" in result.stdout:
            return True, "registered"
        return False, "not found in Docker runtimes"
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False, "skipped (Docker not available)"


def _check_runtime_image() -> tuple[bool, str]:
    """Check if nerdit-runtime:0.1 Docker image exists."""
    try:
        result = subprocess.run(
            ["docker", "image", "inspect", "nerdit-runtime:0.1"],
            capture_output=True,
            timeout=10,
        )
        if result.returncode == 0:
            return True, "available"
        return False, "image not found"
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False, "skipped (Docker not available)"


# ---------------------------------------------------------------------------
# Install helpers
# ---------------------------------------------------------------------------


def _run_install(description: str, cmd: list[str], *, shell: bool = False) -> bool:
    """Run an install command with user-visible output. Returns success."""
    console.print(f"  [dim]Running: {' '.join(cmd)}[/dim]")
    try:
        if shell:
            result = subprocess.run(
                " ".join(cmd),
                shell=True,
                timeout=300,  # noqa: S602
            )
        else:
            result = subprocess.run(cmd, timeout=300)
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        console.print(f"  [red]Failed: {exc}[/red]")
        return False


def _install_python() -> bool:
    return _run_install(
        "Python 3.11",
        ["sudo", "apt-get", "install", "-y", "python3.11"],
    )


def _install_nvidia_driver() -> bool:
    ok = _run_install(
        "NVIDIA Driver",
        ["sudo", "apt-get", "install", "-y", "nvidia-driver-535"],
    )
    if ok:
        console.print("  [yellow]A reboot may be required.[/yellow]")
    return ok


def _install_docker() -> bool:
    ok = _run_install(
        "Docker Engine",
        ["sh", "-c", "curl -fsSL https://get.docker.com | sudo sh"],
    )
    if ok:
        subprocess.run(
            ["sudo", "usermod", "-aG", "docker", str(Path.home().name)],
            timeout=10,
        )
        console.print("  [yellow]Log out and back in for group changes to take effect.[/yellow]")
    return ok


def _install_nvidia_toolkit() -> bool:
    cmds = [
        "curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey"
        " | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg",
        "curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/"
        "nvidia-container-toolkit.list"
        " | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/"
        "nvidia-container-toolkit-keyring.gpg] https://#g'"
        " | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list"
        " > /dev/null",
        "sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit",
        "sudo nvidia-ctk runtime configure --runtime=docker",
        "sudo systemctl restart docker",
    ]
    for cmd in cmds:
        result = subprocess.run(cmd, shell=True, timeout=120)  # noqa: S602
        if result.returncode != 0:
            console.print(f"  [red]Step failed: {cmd}[/red]")
            return False
    return True


def _find_dockerfile() -> Path | None:
    candidates = [
        Path("docker/Dockerfile"),
        Path.cwd() / "docker" / "Dockerfile",
    ]
    pkg_root = Path(__file__).resolve().parents[4]
    candidates.append(pkg_root / "docker" / "Dockerfile")
    for path in candidates:
        resolved = path.resolve()
        if resolved.is_file():
            return resolved
    return None


def _install_runtime_image() -> bool:
    dockerfile = _find_dockerfile()
    if dockerfile is None:
        console.print("  [red]Dockerfile not found. Cannot build image.[/red]")
        return False
    return _run_install(
        "nerdit-runtime:0.1",
        ["docker", "build", "-t", "nerdit-runtime:0.1", str(dockerfile.parent)],
    )


# ---------------------------------------------------------------------------
# Dependency registry
# ---------------------------------------------------------------------------

_DEPS: list[
    tuple[str, callable, callable | None, str]  # type: ignore[type-arg]
] = [
    (
        "Python >=3.11",
        _check_python,
        _install_python,
        "sudo apt install python3.11",
    ),
    (
        "NVIDIA Driver (>=535)",
        _check_nvidia_driver,
        _install_nvidia_driver,
        "sudo apt install nvidia-driver-535",
    ),
    (
        "libnvidia-ml.so.1",
        _check_nvidia_lib,
        None,  # installed with driver
        "Provided by NVIDIA driver — try: sudo ldconfig",
    ),
    (
        "Docker Engine",
        _check_docker,
        _install_docker,
        "curl -fsSL https://get.docker.com | sudo sh",
    ),
    (
        "NVIDIA Container Toolkit",
        _check_nvidia_toolkit,
        _install_nvidia_toolkit,
        "sudo apt install nvidia-container-toolkit",
    ),
    (
        "nerdit-runtime:0.1",
        _check_runtime_image,
        _install_runtime_image,
        "docker build -t nerdit-runtime:0.1 docker/",
    ),
]


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------


def check_deps(
    install: bool = typer.Option(
        False,
        "--install",
        "-i",
        help="Offer to install missing dependencies (with confirmation)",
    ),
) -> None:
    """Check system dependencies and optionally install missing ones."""
    results: list[tuple[str, bool, str]] = []
    for name, check_fn, _, _ in _DEPS:
        ok, detail = check_fn()
        results.append((name, ok, detail))

    # Display table
    table = Table(title="Nerdit — Dependency Check")
    table.add_column("Dependency", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Detail")

    for name, ok, detail in results:
        status = "[green]✓[/green]" if ok else "[red]✗[/red]"
        detail_style = "" if ok else "[yellow]"
        detail_end = "" if ok else "[/yellow]"
        table.add_row(name, status, f"{detail_style}{detail}{detail_end}")

    console.print()
    console.print(table)
    console.print()

    missing = [(i, name) for i, (name, ok, _) in enumerate(results) if not ok]
    if not missing:
        console.print("[bold green]All dependencies are installed.[/bold green]")
        return

    console.print(
        f"[yellow]{len(missing)} missing dependenc{'y' if len(missing) == 1 else 'ies'}.[/yellow]"
    )

    if not install:
        console.print("[dim]Run with --install to interactively install missing deps.[/dim]")
        console.print()
        for idx, name in missing:
            _, _, _, hint = _DEPS[idx]
            console.print(f"  [dim]{name}:[/dim] {hint}")
        raise typer.Exit(1)

    # Interactive install flow
    console.print()
    any_installed = False
    for idx, name in missing:
        _, _, install_fn, hint = _DEPS[idx]
        if install_fn is None:
            console.print(f"[dim]{name}: no automatic installer — {hint}[/dim]")
            continue
        if typer.confirm(f"Install {name}?", default=False):
            success = install_fn()
            if success:
                console.print(f"  [green]✓ {name} installed[/green]")
                any_installed = True
            else:
                console.print(f"  [red]✗ {name} installation failed[/red]")
        else:
            console.print(f"  [dim]Skipped {name}[/dim]")

    # Re-check if anything was installed
    if any_installed:
        console.print("\n[bold]Re-checking...[/bold]\n")
        still_missing = 0
        for name, check_fn, _, _ in _DEPS:
            ok, detail = check_fn()
            status = "[green]✓[/green]" if ok else "[red]✗[/red]"
            console.print(f"  {status} {name}: {detail}")
            if not ok:
                still_missing += 1
        if still_missing == 0:
            console.print("\n[bold green]All dependencies are now installed.[/bold green]")
        else:
            console.print(
                f"\n[yellow]{still_missing} dependenc{'y' if still_missing == 1 else 'ies'}"
                " still missing.[/yellow]"
            )
            raise typer.Exit(1)
    else:
        raise typer.Exit(1)
