"""Register Typer commands with aliases and an optional ASCII-art banner."""

import inspect
from collections.abc import Callable, Iterable
from typing import Any

import typer
from typer.core import TyperCommand
from typer.main import get_command_name
from typer.models import CommandFunctionType, Default

from ._helpers import BLANK_SHORT_HELP, first_paragraph, format_display_name, normalize_aliases
from .ascii import DEFAULT_ASCII_FONT, get_ascii_help_text


def command(  # noqa: PLR0913
    app: typer.Typer,
    *,
    name: str | None = None,
    aliases: Iterable[str] | None = None,
    ascii_name: str | None = None,
    ascii_font: str = DEFAULT_ASCII_FONT,
    cls: type[TyperCommand] | None = None,
    context_settings: dict[Any, Any] | None = None,
    help: str | None = None,  # noqa: A002
    epilog: str | None = None,
    short_help: str | None = None,
    options_metavar: str | None = Default(None),
    add_help_option: bool = True,
    no_args_is_help: bool = False,
    hidden: bool = False,
    deprecated: bool = False,
    rich_help_panel: str | None = Default(None),
) -> Callable[[CommandFunctionType], CommandFunctionType]:
    """Register the decorated function as a command of `app`, like `@app.command()`.

    When `aliases` are given, the command can be called by its name or by any
    alias. The name and the aliases are registered as hidden commands, and one
    visible entry such as `list (ls, l)` is shown in the help output.

    When `ascii_name` is given, the command's help page starts with
    `ascii_name` drawn as an ASCII-art banner. The commands list still shows
    the plain help text.

    Args:
        app: The Typer app to add the command to.
        name: The command name. Defaults to the function name in kebab case.
        aliases: Other names the command can be called by. A single string
            is treated as one alias.
        ascii_name: Text drawn as an ASCII-art banner at the top of the help.
        ascii_font: The pyfiglet font used for `ascii_name`.
        cls: Same as in `typer.Typer.command`.
        context_settings: Same as in `typer.Typer.command`.
        help: The help text. Defaults to the function's docstring.
        epilog: Same as in `typer.Typer.command`.
        short_help: The text shown in the commands list. Defaults to the
            first paragraph of the help text.
        options_metavar: Same as in `typer.Typer.command`.
        add_help_option: Same as in `typer.Typer.command`.
        no_args_is_help: Same as in `typer.Typer.command`.
        hidden: Hide the command, including its aliases, from the help output.
        deprecated: Same as in `typer.Typer.command`.
        rich_help_panel: Same as in `typer.Typer.command`.

    Returns:
        A decorator that registers the function and returns it unchanged.

    Raises:
        ValueError: If an alias is empty, or `ascii_name` is empty.

    Example:
    ```python
    import typer

    from typer_swissknife import command

    app = typer.Typer()


    @command(app, name="list", aliases=("ls", "l"), ascii_name="Users", help="List all users.")
    def get_all() -> None:
        print("Getting users ...")
    ```

    """

    def decorator(fn: CommandFunctionType) -> CommandFunctionType:
        command_name = name or get_command_name(fn.__name__)
        alias_names = normalize_aliases(aliases, name=command_name)

        help_text = help
        short_help_text = short_help
        if ascii_name is not None:
            body = help if help is not None else inspect.getdoc(fn)
            help_text = get_ascii_help_text(
                ascii_name,
                body=body,
                font=ascii_font,
                markup_mode=app.rich_markup_mode,
            )
            if short_help_text is None:
                short_help_text = first_paragraph(body) or BLANK_SHORT_HELP

        kwargs: dict[str, Any] = {
            "cls": cls,
            "context_settings": context_settings,
            "help": help_text,
            "epilog": epilog,
            "short_help": short_help_text,
            "options_metavar": options_metavar,
            "add_help_option": add_help_option,
            "no_args_is_help": no_args_is_help,
            "deprecated": deprecated,
            "rich_help_panel": rich_help_panel,
        }

        if alias_names:
            for hidden_name in (command_name, *alias_names):
                app.command(hidden_name, hidden=True, **kwargs)(fn)

        app.command(format_display_name(command_name, alias_names), hidden=hidden, **kwargs)(fn)
        return fn

    return decorator
