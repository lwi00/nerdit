"""Nerdit CLI application."""

import typer

import nerdit

app = typer.Typer(
    name="nerdit",
    help="The local AI engine — HPC orchestrator for local GPUs",
    no_args_is_help=True,
)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"nerdit {nerdit.__version__}")
        raise typer.Exit()


@app.callback()
def main_callback(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    pass


# Import and register commands (deferred to avoid circular imports)
def _register_commands() -> None:
    from nerdit.cli.commands.check_deps import check_deps  # noqa: F811
    from nerdit.cli.commands.cleanup import cleanup  # noqa: F811
    from nerdit.cli.commands.connect import connect  # noqa: F811
    from nerdit.cli.commands.init import init  # noqa: F811
    from nerdit.cli.commands.logs import logs  # noqa: F811
    from nerdit.cli.commands.run import run  # noqa: F811
    from nerdit.cli.commands.status import status  # noqa: F811
    from nerdit.cli.commands.stop import stop  # noqa: F811
    from nerdit.cli.commands.token import token  # noqa: F811

    app.command(name="check-deps")(check_deps)
    app.command()(init)
    app.command()(run)
    app.command()(status)
    app.command()(logs)
    app.command()(stop)
    app.command()(cleanup)
    app.command()(connect)
    app.command()(token)


_register_commands()


def main() -> None:
    app()
