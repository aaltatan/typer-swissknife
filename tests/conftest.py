from collections.abc import Callable

import pytest
import typer
from typer.core import TyperCommand, TyperGroup
from typer.main import get_command
from typer.testing import CliRunner, Result

Invoke = Callable[..., Result]
GetCommands = Callable[[typer.Typer], dict[str, TyperCommand | TyperGroup]]


@pytest.fixture
def invoke() -> Invoke:
    """Run a Typer app with a wide, fixed terminal so help output is stable."""
    runner = CliRunner()

    def _invoke(app: typer.Typer, *args: str) -> Result:
        return runner.invoke(app, list(args), env={"COLUMNS": "200", "TERMINAL_WIDTH": "200"})

    return _invoke


@pytest.fixture
def get_commands() -> GetCommands:
    """Return the Click commands registered on a Typer app, keyed by name."""

    def _get_commands(app: typer.Typer) -> dict[str, TyperCommand | TyperGroup]:
        group = get_command(app)
        assert isinstance(group, TyperGroup)
        return dict(group.commands)

    return _get_commands
