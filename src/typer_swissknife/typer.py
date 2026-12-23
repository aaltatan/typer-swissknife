"""Register Typer sub-apps with aliases and an optional ASCII-art banner."""

from collections.abc import Callable, Iterable
from typing import Any, Final

import typer
from typer.core import TyperGroup
from typer.main import solve_typer_info_help
from typer.models import Default, DefaultPlaceholder, TyperInfo

from ._class_group import build_class_app
from ._completion import enable_alias_completion
from ._helpers import BLANK_SHORT_HELP, first_paragraph, format_display_name, normalize_aliases
from .ascii import DEFAULT_ASCII_FONT, get_ascii_help_text

# Typer resolves these placeholders against the settings of the sub-app, so
# arguments that are not passed here do not override them.
_DEFAULT_NONE: Final = Default(None)
_DEFAULT_FALSE: Final = Default(False)  # noqa: FBT003
_DEFAULT_TRUE: Final = Default(True)  # noqa: FBT003


def add_typer(  # noqa: PLR0913
    app: typer.Typer,
    sub_app: typer.Typer | object,
    *,
    name: str | None = _DEFAULT_NONE,
    aliases: Iterable[str] | None = None,
    ascii_name: str | None = None,
    ascii_font: str = DEFAULT_ASCII_FONT,
    cls: type[TyperGroup] | None = _DEFAULT_NONE,
    invoke_without_command: bool = _DEFAULT_FALSE,
    no_args_is_help: bool = _DEFAULT_FALSE,
    subcommand_metavar: str | None = _DEFAULT_NONE,
    chain: bool = _DEFAULT_FALSE,
    result_callback: Callable[..., Any] | None = _DEFAULT_NONE,
    # Command
    context_settings: dict[Any, Any] | None = _DEFAULT_NONE,
    callback: Callable[..., Any] | None = _DEFAULT_NONE,
    help: str | None = _DEFAULT_NONE,  # noqa: A002
    epilog: str | None = _DEFAULT_NONE,
    short_help: str | None = _DEFAULT_NONE,
    options_metavar: str | None = _DEFAULT_NONE,
    add_help_option: bool = _DEFAULT_TRUE,
    hidden: bool = _DEFAULT_FALSE,
    deprecated: bool = _DEFAULT_FALSE,
    # Rich settings
    rich_help_panel: str | None = _DEFAULT_NONE,
) -> typer.Typer:
    """Add `sub_app` to `app` as a command group, like `app.add_typer()`.

    Settings that are not passed here keep the values set on `sub_app` itself,
    for example in `typer.Typer(help=...)` or `@sub_app.callback()`.

    When `aliases` are given, the group can be called by its name or by any
    alias. The name and the aliases are registered as hidden groups, and one
    visible entry such as `admin (a)` is shown in the help output.

    When `ascii_name` is given, the group's help page starts with `ascii_name`
    drawn as an ASCII-art banner. The commands list still shows the plain
    help text.

    `sub_app` can also be a class or an instance of one. Its methods marked
    with `@command()` (without an app) become the commands of a new sub-app of
    the same type as `app`, named after the class in kebab case, with the
    class docstring as help. An instance is used as is. A class is
    instantiated on every command call, and the parameters of its `__init__`
    become parameters of every command, so `typer_di.Depends` can inject
    into `__init__`.

    Args:
        app: The parent Typer app.
        sub_app: The Typer app added as a command group, or a class or
            instance whose marked methods become the commands.
        name: The group name. Defaults to the name set on `sub_app`.
        aliases: Other names the group can be called by. A single string is
            treated as one alias.
        ascii_name: Text drawn as an ASCII-art banner at the top of the help.
        ascii_font: The pyfiglet font used for `ascii_name`.
        cls: Same as in `typer.Typer.add_typer`.
        invoke_without_command: Same as in `typer.Typer.add_typer`.
        no_args_is_help: Same as in `typer.Typer.add_typer`.
        subcommand_metavar: Same as in `typer.Typer.add_typer`.
        chain: Same as in `typer.Typer.add_typer`.
        result_callback: Same as in `typer.Typer.add_typer`.
        context_settings: Same as in `typer.Typer.add_typer`.
        callback: Same as in `typer.Typer.add_typer`.
        help: The help text. Defaults to the help set on `sub_app`.
        epilog: Same as in `typer.Typer.add_typer`.
        short_help: The text shown in the commands list. Defaults to the
            first paragraph of the help text.
        options_metavar: Same as in `typer.Typer.add_typer`.
        add_help_option: Same as in `typer.Typer.add_typer`.
        hidden: Hide the group, including its aliases, from the help output.
        deprecated: Same as in `typer.Typer.add_typer`.
        rich_help_panel: Same as in `typer.Typer.add_typer`.

    Returns:
        The added sub-app, so more groups can be added to it.

    Raises:
        ValueError: If `aliases` are given but neither `name` nor `sub_app`
            has a name, if an alias is empty, if `ascii_name` is empty, or if
            a class has no marked methods or a parameter that cannot be a
            command parameter.

    Example:
    ```python
    import typer

    from typer_swissknife import add_typer

    app = typer.Typer()
    admin = typer.Typer(help="Administrative commands.")

    add_typer(app, admin, name="admin", aliases=("a",), ascii_name="Admin")
    ```

    """
    if not isinstance(sub_app, typer.Typer):
        sub_app = build_class_app(app, sub_app)

    group_name = _resolve_name(name, sub_app)
    alias_names = normalize_aliases(aliases, name=group_name)

    help_text = help
    short_help_text = short_help
    if ascii_name is not None:
        body = solve_typer_info_help(TyperInfo(sub_app, callback=callback, help=help)) or None
        help_text = get_ascii_help_text(
            ascii_name,
            body=body,
            font=ascii_font,
            markup_mode=app.rich_markup_mode,
        )
        if isinstance(short_help_text, DefaultPlaceholder):
            short_help_text = first_paragraph(body) or BLANK_SHORT_HELP

    kwargs: dict[str, Any] = {
        "invoke_without_command": invoke_without_command,
        "no_args_is_help": no_args_is_help,
        "subcommand_metavar": subcommand_metavar,
        "chain": chain,
        "result_callback": result_callback,
        "context_settings": context_settings,
        "callback": callback,
        "help": help_text,
        "epilog": epilog,
        "short_help": short_help_text,
        "options_metavar": options_metavar,
        "add_help_option": add_help_option,
        "deprecated": deprecated,
        "rich_help_panel": rich_help_panel,
    }

    # Left out when unset, so apps such as django-typer's apply their own default class.
    if not isinstance(cls, DefaultPlaceholder):
        kwargs["cls"] = cls

    if alias_names:
        if group_name is None:
            msg = "A name is required to register aliases; pass `name` or set it on the sub-app"
            raise ValueError(msg)

        enable_alias_completion(app)

        for hidden_name in (group_name, *alias_names):
            app.add_typer(sub_app, name=hidden_name, hidden=True, **kwargs)

        display_name: str | None = format_display_name(group_name, alias_names)
    else:
        # An explicit `None` would override the name set on `sub_app`.
        display_name = _DEFAULT_NONE if name is None else name

    app.add_typer(sub_app, name=display_name, hidden=hidden, **kwargs)

    return sub_app


def _resolve_name(name: str | None, sub_app: typer.Typer) -> str | None:
    """Return `name` if it was passed, else the name set on `sub_app`, else `None`."""
    if not isinstance(name, DefaultPlaceholder) and name is not None:
        return name

    sub_app_name = sub_app.info.name
    if isinstance(sub_app_name, DefaultPlaceholder):
        return None

    return sub_app_name
