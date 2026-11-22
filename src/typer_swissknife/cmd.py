"""Register Typer commands with aliases and an optional ASCII-art banner."""

import functools
import inspect
from collections.abc import Callable, Iterable
from typing import Any

import typer
from typer._click.exceptions import UsageError
from typer._click.globals import get_current_context
from typer._click.types import ParamType, convert_type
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

    When the function takes `**kwargs`, undeclared options such as
    `--num1 10` or `--num1=10` are collected into it, with dashes in the
    name turned into underscores. Each value is converted with the
    annotation of `**kwargs` (for example `**options: int`), or kept as a
    string when it has none.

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

        target, extra_settings = _with_extra_options(fn)

        kwargs: dict[str, Any] = {
            "cls": cls,
            "context_settings": {**extra_settings, **(context_settings or {})} or None,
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
                app.command(hidden_name, hidden=True, **kwargs)(target)

        app.command(format_display_name(command_name, alias_names), hidden=hidden, **kwargs)(target)

        return fn

    return decorator


def _with_extra_options(fn: Callable[..., Any]) -> tuple[Callable[..., Any], dict[str, Any]]:
    """Wrap `fn` so undeclared options are passed to its `**kwargs`.

    Returns `fn` and no context settings when it has no `**kwargs`.
    """
    signature = inspect.signature(fn)
    var_keyword = next((p for p in signature.parameters.values() if p.kind is p.VAR_KEYWORD), None)

    if var_keyword is None:
        return fn, {}

    annotation = (
        None if var_keyword.annotation is inspect.Parameter.empty else var_keyword.annotation
    )
    param_type = convert_type(annotation)

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        ctx = get_current_context()
        extra = _parse_extra_options(ctx.args, param_type, ctx)

        clashes = extra.keys() & kwargs.keys()

        if clashes:
            msg = f"Option --{min(clashes).replace('_', '-')} clashes with a declared parameter"
            raise UsageError(msg, ctx)

        return fn(*args, **kwargs, **extra)

    # Typer builds its parameters from this signature, so `**kwargs` is left out.
    wrapper.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[p for p in signature.parameters.values() if p is not var_keyword],
    )

    return wrapper, {"allow_extra_args": True, "ignore_unknown_options": True}


def _parse_extra_options(
    args: list[str], param_type: ParamType, ctx: typer.Context
) -> dict[str, Any]:
    """Parse `--key value` and `--key=value` pairs from `args` into a dict."""
    options: dict[str, Any] = {}
    remaining = iter(args)

    for arg in remaining:
        if not arg.startswith("--") or arg == "--":
            msg = f"Got unexpected extra argument ({arg})"
            raise UsageError(msg, ctx)

        flag, has_value, value = arg.partition("=")
        key = flag[2:].replace("-", "_")

        if not key.isidentifier():
            msg = f"Invalid option name: {flag}"
            raise UsageError(msg, ctx)

        if not has_value:
            value = next(remaining, None)

            if value is None or value.startswith("--"):
                msg = f"Option {flag} requires a value"
                raise UsageError(msg, ctx)

        options[key] = param_type.convert(value, None, ctx)

    return options
