"""Pydantic validation of `**kwargs`, and options declared with `Unpack[TypedDict]`."""

import dataclasses
import functools
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal, NotRequired, Required, TypedDict, Unpack

import pytest
import typer
from pydantic import Field
from typer.testing import Result
from typer_di import Depends, TyperDI
from typer_swissknife import add_typer, command

from .conftest import Invoke


def run(invoke: Invoke, fn: Callable[..., Any], *args: str, app: typer.Typer | None = None) -> Result:
    app = app or typer.Typer()
    command(app, name="run")(fn)

    return invoke(app, *args)


def convert(invoke: Invoke, annotation: Any, *args: str) -> tuple[Result, dict[str, Any]]:
    received: dict[str, Any] = {}

    def fn(**options: annotation) -> None:  # type: ignore[valid-type]
        received.update(options)

    return run(invoke, fn, *args), received


@dataclasses.dataclass
class Money:
    amount: str


class Tag:
    def __init__(self, name: str) -> None:
        self.name = name

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Tag) and other.name == self.name

    __hash__ = None  # type: ignore[assignment]


def shout(value: str) -> str:
    return value.upper()


@pytest.mark.parametrize(
    ("annotation", "args", "expected"),
    [
        (Annotated[int, Field(gt=0)], ("--a", "3"), 3),
        (int | None, ("--a", "3"), 3),
        (Literal["x", "y"], ("--a", "x"), "x"),
        (Decimal, ("--a", "1.5"), Decimal("1.5")),
        (list[int], ("--a", "1", "--a=2"), [1, 2]),
        (list[int], ("--a", "1"), [1]),
        (set[int], ("--a", "1", "--a", "1"), {1}),
        (tuple[int, ...], ("--a", "1", "--a", "2"), (1, 2)),
        (Annotated[list[int], Field(max_length=2)], ("--a", "1", "--a", "2"), [1, 2]),
        (list[int] | None, ("--a", "1", "--a", "2"), [1, 2]),
        (int, ("--a", "1", "--a", "2"), 2),
        (shout, ("--a", "hi"), "HI"),
        (functools.partial(int, base=2), ("--a", "101"), 5),
        (Money, ("--a", "5"), Money("5")),
        (Tag, ("--a", "core"), Tag("core")),
    ],
)
def test_converts(invoke: Invoke, annotation: Any, args: tuple[str, ...], expected: Any) -> None:
    result, received = convert(invoke, annotation, *args)

    assert result.exit_code == 0, result.output
    assert received == {"a": expected}


def test_accepts_datetime_with_timezone(invoke: Invoke) -> None:
    _, received = convert(invoke, datetime, "--at", "2026-01-01T00:00:00+02:00")

    assert received["at"].utcoffset() == timedelta(hours=2)


@pytest.mark.parametrize(
    ("annotation", "value", "error"),
    [
        (Annotated[int, Field(gt=0)], "-3", "Input should be greater than 0"),
        (Literal["x", "y"], "z", "Input should be 'x' or 'y'"),
        (Decimal, "abc", "Input should be a valid decimal"),
        (list[int], "abc", "Input should be a valid integer"),
        (functools.partial(int, base=2), "9", "'9' is not a valid"),
    ],
)
def test_rejects(invoke: Invoke, annotation: Any, value: str, error: str) -> None:
    result, received = convert(invoke, annotation, "--a", value)

    assert result.exit_code == 2
    assert f"Invalid value for --a: {error}" in result.output
    assert received == {}


def test_resolves_string_annotation(invoke: Invoke) -> None:
    received: dict[str, Any] = {}

    def fn(**options: "int") -> None:
        received.update(options)

    run(invoke, fn, "--a", "1")

    assert received == {"a": 1}


class Filters(TypedDict, total=False):
    owner: Required[Annotated[str, typer.Option("--owner", "-o", help="Owner name.")]]
    page_size: Annotated[int, Field(gt=0)]
    tags: list[str]
    archived: bool
    options: str


class Page(TypedDict):
    number: int
    size: NotRequired[int]


class TestTypedDict:
    def invoke_filters(self, invoke: Invoke, *args: str) -> tuple[Result, list[dict[str, Any]]]:
        calls: list[dict[str, Any]] = []

        def fn(name: str, **options: Unpack[Filters]) -> None:
            calls.append({"name": name, **options})

        return run(invoke, fn, *args), calls

    def test_passes_only_given_options(self, invoke: Invoke) -> None:
        result, calls = self.invoke_filters(invoke, "x", "-o", "me")

        assert result.exit_code == 0, result.output
        assert calls == [{"name": "x", "owner": "me"}]

    def test_converts_each_option_with_its_type(self, invoke: Invoke) -> None:
        args = ("--owner", "me", "--page-size", "5", "x", "--tags", "a", "--tags", "b", "--no-archived")
        result, calls = self.invoke_filters(invoke, *args, "--options", "z")

        assert result.exit_code == 0, result.output
        assert calls == [
            {
                "name": "x",
                "owner": "me",
                "page_size": 5,
                "tags": ["a", "b"],
                "archived": False,
                "options": "z",
            },
        ]

    @pytest.mark.parametrize(
        ("args", "error"),
        [
            (("x",), "Missing option '--owner'"),
            (("x", "-o", "me", "--page-size", "0"), "greater than 0"),
            (("x", "-o", "me", "--unknown", "1"), "No such option"),
        ],
    )
    def test_rejects(self, invoke: Invoke, args: tuple[str, ...], error: str) -> None:
        result, calls = self.invoke_filters(invoke, *args)

        assert result.exit_code == 2
        assert error in result.output
        assert calls == []

    def test_lists_options_in_help(self, invoke: Invoke) -> None:
        result, _ = self.invoke_filters(invoke, "--help")

        assert "--page-size" in result.output
        assert "Owner name." in result.output

    def test_resolves_string_annotation(self, invoke: Invoke) -> None:
        calls: list[Any] = []

        def fn(**options: "Unpack[Page]") -> None:
            calls.append(options)

        run(invoke, fn, "--number", "2")

        assert calls == [{"number": 2}]

    def test_works_in_class_group_with_typer_di(self, invoke: Invoke) -> None:
        def get_user(user: str = typer.Option("guest")) -> str:
            return user.upper()

        class Users:
            def __init__(self, user: Annotated[str, Depends(get_user)]) -> None:
                self.user = user

            @command(aliases=("ls",))
            def list(self, **page: Unpack[Page]) -> None:
                typer.echo(f"{self.user} {page}")

        app = TyperDI()
        add_typer(app, Users)
        result = invoke(app, "users", "ls", "--number", "2", "--user", "bob")

        assert result.output == "BOB {'number': 2}\n"

    def test_rejects_name_of_declared_parameter(self) -> None:
        def fn(number: int, **page: Unpack[Page]) -> None: ...  # type: ignore[misc]

        with pytest.raises(ValueError, match="number"):
            command(typer.Typer())(fn)
