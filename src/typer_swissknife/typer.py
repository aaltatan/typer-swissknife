from collections.abc import Callable, Iterable
from typing import Any

import typer
from typer.core import TyperGroup

from .ascii import get_ascii_help_text


def add_typer(  # noqa: PLR0913
    app: typer.Typer,
    sub_app: typer.Typer,
    *,
    name: str | None = None,
    ascii_name: str | None = None,
    aliases: Iterable[str] | None = None,
    cls: type[TyperGroup] | None = None,
    invoke_without_command: bool = False,
    no_args_is_help: bool = False,
    subcommand_metavar: str | None = None,
    chain: bool = False,
    result_callback: Callable[..., Any] | None = None,
    # Command
    context_settings: dict[Any, Any] | None = None,
    callback: Callable[..., Any] | None = None,
    help: str | None = None,  # noqa: A002
    epilog: str | None = None,
    options_metavar: str | None = None,
    add_help_option: bool = True,
    hidden: bool = False,
    deprecated: bool = False,
    # Rich settings
    rich_help_panel: str | None = None,
) -> None:
    """Register a typer instance."""
    kwargs = {
        "cls": cls,
        "invoke_without_command": invoke_without_command,
        "no_args_is_help": no_args_is_help,
        "subcommand_metavar": subcommand_metavar,
        "chain": chain,
        "result_callback": result_callback,
        "context_settings": context_settings,
        "callback": callback,
        "epilog": epilog,
        "options_metavar": options_metavar,
        "add_help_option": add_help_option,
        "deprecated": deprecated,
        "rich_help_panel": rich_help_panel,
    }

    help_text = None

    if name is not None:
        help_text = get_ascii_help_text(ascii_name, body=help) if ascii_name else help

        if aliases is not None:
            for alias in aliases:
                app.add_typer(sub_app, name=alias, hidden=True, help=help_text, **kwargs)

            name = f"{name} ({', '.join(aliases)})"

    app.add_typer(sub_app, name=name, hidden=hidden, help=help_text, short_help=help, **kwargs)
