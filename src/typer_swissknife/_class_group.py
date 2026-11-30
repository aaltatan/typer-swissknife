"""Build a Typer sub-app from the methods of a class marked with `command()`."""

import functools
import inspect
import re
from collections.abc import Callable
from typing import Any, Final

import typer
from typer.main import get_command_name

from .cmd import COMMAND_OPTIONS_ATTR, register_command

# Before an uppercase letter that follows a lowercase letter or digit, or that starts a word
# after an acronym (`HTTPServer` -> `HTTP-Server`).
_WORD_BOUNDARY: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")

_KEYWORD_KINDS: Final = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)


def build_class_app(app: typer.Typer, group: object) -> typer.Typer:
    """Return a sub-app of the same type as `app` with the marked methods of `group`.

    `group` is a class or an instance. An instance is used as is. A class is
    instantiated on every command call, and the parameters of its `__init__`
    become parameters of every command.

    Raises:
        ValueError: If `group` has no marked methods, or a parameter cannot be
            turned into a command parameter.

    """
    cls = group if isinstance(group, type) else type(group)

    # `type(app)` keeps subclasses such as `typer_di.TyperDI`, so their features work on methods.
    sub_app = type(app)(name=_kebab_case(cls.__name__), help=inspect.getdoc(cls))

    members: dict[str, Any] = {}

    # Base classes first, so commands keep their definition order and subclasses override.
    for klass in reversed(cls.__mro__[:-1]):
        members.update(vars(klass))

    registered = 0

    for attr_name, raw in members.items():
        options = _command_options(raw)

        if options is None:
            continue

        if group is not cls or isinstance(raw, (staticmethod, classmethod)):
            fn = _unbound(getattr(group, attr_name))
        else:
            fn = _instantiating_command(cls, raw)

        register_command(sub_app, fn, options)
        registered += 1

    if not registered:
        msg = f"{cls.__name__} has no methods decorated with @command()"
        raise ValueError(msg)

    return sub_app


def _kebab_case(class_name: str) -> str:
    """Return a class name such as `HTTPServer` or `UserRoles` as `http-server` or `user-roles`."""
    return get_command_name(_WORD_BOUNDARY.sub("-", class_name))


def _unbound(method: Callable[..., Any]) -> Callable[..., Any]:
    """Return a plain function that calls `method`.

    django-typer reads `__func__` of a bound method, sees `self` and passes its
    own command as `self`, so the bound method is hidden behind a function.
    """

    @functools.wraps(method)
    def run(*args: Any, **kwargs: Any) -> Any:
        return method(*args, **kwargs)

    return run


def _command_options(raw: object) -> dict[str, Any] | None:
    """Return the options stored by `command()` on a class attribute, or `None`."""
    options = getattr(raw, COMMAND_OPTIONS_ATTR, None)

    if options is None:
        # `@staticmethod` or `@classmethod` above `@command()`.
        options = getattr(getattr(raw, "__func__", None), COMMAND_OPTIONS_ATTR, None)

    return options


def _instantiating_command(cls: type, method: Callable[..., Any]) -> Callable[..., Any]:
    """Return a function that builds `cls` from its `__init__` parameters and calls `method`.

    Its signature lists the `__init__` parameters, then the method parameters,
    without `self`. All of them are keyword-only, so a parameter without a
    default may follow one with a default.
    """
    # The signature of the class is the one `cls(...)` is called with, so `self` is already gone.
    init_params = _checked(
        list(inspect.signature(cls, eval_str=True).parameters.values()),
        f"{cls.__name__}.__init__",
    )
    method_params = _checked(
        list(inspect.signature(method, eval_str=True).parameters.values())[1:],
        f"{cls.__name__}.{method.__name__}",
        allow_var_keyword=True,
    )

    clashes = {p.name for p in init_params} & {p.name for p in method_params}

    if clashes:
        msg = (
            f"{cls.__name__}.{method.__name__} parameter {min(clashes)!r} "
            f"clashes with {cls.__name__}.__init__"
        )
        raise ValueError(msg)

    init_names = [p.name for p in init_params]

    @functools.wraps(method, assigned=("__module__", "__name__", "__qualname__", "__doc__"))
    def run(**values: Any) -> Any:
        instance = cls(**{name: values.pop(name) for name in init_names})

        return method(instance, **values)

    run.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
        [
            p if p.kind is p.VAR_KEYWORD else p.replace(kind=p.KEYWORD_ONLY)
            for p in (*init_params, *method_params)
        ],
    )

    return run


def _checked(
    params: list[inspect.Parameter],
    owner: str,
    *,
    allow_var_keyword: bool = False,
) -> list[inspect.Parameter]:
    """Return `params` if each one can be passed by keyword.

    Raises:
        ValueError: If a parameter is positional-only or `*args`, or is
            `**kwargs` and `allow_var_keyword` is false.

    """
    for param in params:
        is_var_keyword = param.kind is param.VAR_KEYWORD

        if param.kind not in _KEYWORD_KINDS and not (allow_var_keyword and is_var_keyword):
            msg = f"{owner} parameter {param.name!r} cannot be a command parameter"
            raise ValueError(msg)

    return params
