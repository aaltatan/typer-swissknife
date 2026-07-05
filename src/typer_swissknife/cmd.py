from collections.abc import Callable, Iterable
from typing import Any

import typer
from typer.core import TyperCommand
from typer.models import CommandFunctionType, Default


def _build_command_name(
    *,
    fn_name: str,
    custom_name: str | None = None,
    aliases: Iterable[str] | None = None,
    brackets: tuple[str, str] | None = None,
) -> str:
    command = custom_name or fn_name.lower().replace("_", "-")

    rb, lb = brackets or ("(", ")")
    aliases_text = f"{rb}{', '.join(aliases)}{lb}" if aliases else ""

    return f"{command} {aliases_text}".strip()


def command(  # noqa: PLR0913
    app: typer.Typer,
    *,
    name: str | None = None,
    aliases: Iterable[str] | None = None,
    cls: type[TyperCommand] | None = None,
    help: str | None = None,  # noqa: A002
    context_settings: dict[Any, Any] | None = None,
    epilog: str | None = None,
    options_metavar: str | None = Default(None),
    add_help_option: bool = True,
    no_args_is_help: bool = False,
    hidden: bool = False,
    deprecated: bool = False,
    rich_help_panel: str | None = Default(None),
) -> Callable[[CommandFunctionType], CommandFunctionType]:
    """Using the decorator `@app.command`,
    you can define a subcommand of the previously defined Typer app.

    Example:
    ```python
    import typer

    from swissknife import command

    app = typer.Typer()


    @command(app, name="list", aliases=("ls", "l"))
    def get_all():
        print("Getting users ...")
    ```

    """  # noqa: D205, D401
    common_kwargs = {
        "cls": cls,
        "context_settings": context_settings,
        "help": help,
        "epilog": epilog,
        "options_metavar": options_metavar,
        "add_help_option": add_help_option,
        "no_args_is_help": no_args_is_help,
        "deprecated": deprecated,
        "rich_help_panel": rich_help_panel,
    }

    def wrapper(fn: CommandFunctionType) -> CommandFunctionType:
        if aliases is not None:
            app.command(name, short_help=None, hidden=True, **common_kwargs)(fn)
            for alias in aliases:
                app.command(alias, short_help=None, hidden=True, **common_kwargs)(fn)

        command_name = _build_command_name(fn_name=fn.__name__, custom_name=name, aliases=aliases)
        return app.command(command_name, short_help=fn.__doc__, hidden=hidden, **common_kwargs)(fn)

    return wrapper
