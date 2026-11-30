"""Register Typer commands with aliases and an optional ASCII-art banner."""

import functools
import inspect
from collections.abc import Callable, Iterable
from typing import Any, Final

import typer
from typer._click.core import Command, Context, Parameter
from typer._click.exceptions import UsageError
from typer._click.globals import get_current_context
from typer.core import TyperCommand, TyperOption
from typer.main import get_command_name
from typer.models import CommandFunctionType, Default

from ._helpers import BLANK_SHORT_HELP, first_paragraph, format_display_name, normalize_aliases
from .ascii import DEFAULT_ASCII_FONT, get_ascii_help_text

# Attribute that holds the options of a method marked by `command()` without an app.
COMMAND_OPTIONS_ATTR: Final = "__swissknife_command__"


def command(  # noqa: PLR0913
    app: typer.Typer | None = None,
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

    Without `app`, the decorated method is only marked as a command, with
    these options. Nothing is registered until its class is passed to
    `add_typer`. Methods without the decorator are not commands.

    Args:
        app: The Typer app to add the command to. Leave it out to mark a
            method of a class that is passed to `add_typer`.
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
        TypeError: If `app` is left out and the decorated function is not a
            method defined in a class.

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
    options: dict[str, Any] = {
        "name": name,
        "aliases": aliases,
        "ascii_name": ascii_name,
        "ascii_font": ascii_font,
        "cls": cls,
        "context_settings": context_settings,
        "help": help,
        "epilog": epilog,
        "short_help": short_help,
        "options_metavar": options_metavar,
        "add_help_option": add_help_option,
        "no_args_is_help": no_args_is_help,
        "hidden": hidden,
        "deprecated": deprecated,
        "rich_help_panel": rich_help_panel,
    }

    def decorator(fn: CommandFunctionType) -> CommandFunctionType:
        if app is not None:
            register_command(app, fn, options)

            return fn

        qualname_parts = getattr(fn, "__qualname__", "").split(".")

        # A module-level or nested function has no class that `add_typer` could read it from.
        if len(qualname_parts) < 2 or qualname_parts[-2] == "<locals>":
            msg = "command() without an app can only decorate methods"
            raise TypeError(msg)

        setattr(fn, COMMAND_OPTIONS_ATTR, options)

        return fn

    return decorator


def register_command(app: typer.Typer, fn: Callable[..., Any], options: dict[str, Any]) -> None:
    """Register `fn` as a command of `app` with the keyword options of `command()`."""
    command_name = options["name"] or get_command_name(fn.__name__)
    alias_names = normalize_aliases(options["aliases"], name=command_name)

    help_text = options["help"]
    short_help_text = options["short_help"]

    if options["ascii_name"] is not None:
        body = help_text if help_text is not None else inspect.getdoc(fn)
        help_text = get_ascii_help_text(
            options["ascii_name"],
            body=body,
            font=options["ascii_font"],
            markup_mode=app.rich_markup_mode,
        )

        if short_help_text is None:
            short_help_text = first_paragraph(body) or BLANK_SHORT_HELP

    target, extra_settings = _with_extra_options(fn)
    cls = options["cls"]

    if target is not fn:
        cls = _with_extra_option_parsing(cls or _default_command_cls(app))

    kwargs: dict[str, Any] = {
        "context_settings": {**extra_settings, **(options["context_settings"] or {})} or None,
        "help": help_text,
        "epilog": options["epilog"],
        "short_help": short_help_text,
        "options_metavar": options["options_metavar"],
        "add_help_option": options["add_help_option"],
        "no_args_is_help": options["no_args_is_help"],
        "deprecated": options["deprecated"],
        "rich_help_panel": options["rich_help_panel"],
    }

    # Left out when unset, so apps such as django-typer's apply their own default class.
    if cls is not None:
        kwargs["cls"] = cls

    if alias_names:
        for hidden_name in (command_name, *alias_names):
            app.command(hidden_name, hidden=True, **kwargs)(target)

    app.command(format_display_name(command_name, alias_names), hidden=options["hidden"], **kwargs)(
        target,
    )


def _default_command_cls(app: typer.Typer) -> type[TyperCommand]:
    """Return the default `cls` of `app.command()`, such as django-typer's `DTCommand`.

    Walks the MRO, so a pass-through override like `TyperDI.command(*args, **kwargs)`
    does not hide the default of the class it extends.
    """
    for klass in type(app).__mro__:
        method = vars(klass).get("command")

        if method is None:
            continue

        param = inspect.signature(method).parameters.get("cls")
        default = getattr(param, "default", None)

        if isinstance(default, type):
            return default

    return TyperCommand


def _with_extra_options(fn: Callable[..., Any]) -> tuple[Callable[..., Any], dict[str, Any]]:
    """Wrap `fn` so undeclared options are passed to its `**kwargs`.

    Returns `fn` and no context settings when it has no `**kwargs`.
    """
    signature = inspect.signature(fn)
    var_keyword = next((p for p in signature.parameters.values() if p.kind is p.VAR_KEYWORD), None)

    if var_keyword is None:
        return fn, {}

    annotation = var_keyword.annotation

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        ctx = get_current_context()
        extra = _parse_extra_options(ctx.args, annotation, ctx)

        clashes = extra.keys() & ctx.params.keys()

        if clashes:
            msg = f"Option --{min(clashes).replace('_', '-')} clashes with a declared parameter"
            raise UsageError(msg, ctx)

        return fn(*args, **kwargs, **extra)

    # Typer builds its parameters from this signature, so `**kwargs` is left out.
    wrapper.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[p for p in signature.parameters.values() if p is not var_keyword],
    )

    return wrapper, {"allow_extra_args": True, "ignore_unknown_options": True}


class _ExtraOptionParsingMixin(Command):
    """Move undeclared options after the other arguments before Click parses them.

    Click hands an unknown option to the next positional argument, so
    `cmd --num1 10 NAME` would set `NAME` to `--num1`.
    """

    def parse_args(self, ctx: Context, args: list[str]) -> list[str]:
        if ctx.ignore_unknown_options:
            args = _move_extra_options_last(args, self.get_params(ctx))

        return super().parse_args(ctx, args)


def _with_extra_option_parsing(base: type[TyperCommand]) -> type[TyperCommand]:
    """Return a subclass of `base` that accepts undeclared options anywhere."""
    return type(base.__name__, (_ExtraOptionParsingMixin, base), {})


def _move_extra_options_last(args: list[str], params: list[Parameter]) -> list[str]:
    """Return `args` with undeclared `--key value` pairs moved to the end."""
    value_counts: dict[str, int] = {}

    for param in params:
        takes_values = isinstance(param, TyperOption) and not (param.is_flag or param.count)

        for opt in (*param.opts, *param.secondary_opts):
            value_counts[opt] = param.nargs if takes_values else 0

    known: list[str] = []
    extra: list[str] = []
    index = 0

    while index < len(args):
        arg = args[index]
        index += 1

        if arg == "--":
            known.extend(args[index - 1 :])

            break

        flag, has_value, _ = arg.partition("=")

        if flag in value_counts:
            known.append(arg)

            if not has_value:
                known.extend(args[index : index + value_counts[flag]])
                index += value_counts[flag]
        elif arg.startswith("--"):
            extra.append(arg)

            if not has_value and index < len(args) and not args[index].startswith("--"):
                extra.append(args[index])
                index += 1
        else:
            known.append(arg)

    return [*known, *extra]


def _parse_extra_options(args: list[str], annotation: Any, ctx: Context) -> dict[str, Any]:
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
            next_arg = next(remaining, None)

            if next_arg is None or next_arg.startswith("--"):
                msg = f"Option {flag} requires a value"
                raise UsageError(msg, ctx)

            value = next_arg

        try:
            options[key] = _convert(value, annotation)
        except (ValueError, TypeError):
            type_name = getattr(annotation, "__name__", str(annotation))
            msg = f"Invalid value for {flag}: {value!r} is not a valid {type_name}."
            raise UsageError(msg, ctx) from None

    return options


# Same spellings Click accepts for boolean options.
_TRUE_VALUES: Final = frozenset({"1", "true", "t", "yes", "y", "on"})
_FALSE_VALUES: Final = frozenset({"0", "false", "f", "no", "n", "off"})


def _convert(value: str, annotation: Any) -> Any:
    """Convert `value` with the `**kwargs` annotation, keeping it a string if there is none.

    Raises:
        ValueError: If `value` is not valid for `annotation`.

    """
    if annotation in (inspect.Parameter.empty, Any, str):
        return value

    if annotation is bool:
        lowered = value.strip().lower()

        if lowered not in _TRUE_VALUES | _FALSE_VALUES:
            raise ValueError(value)

        return lowered in _TRUE_VALUES

    return annotation(value)
