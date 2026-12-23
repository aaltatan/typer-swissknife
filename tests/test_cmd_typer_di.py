"""`command` with `**kwargs` on a `typer_di.TyperDI` app, which resolves `Depends` parameters."""

from typing import Annotated

import pytest
import typer
from typer_di import Depends, TyperDI
from typer_swissknife import add_typer, command

from .conftest import GetCommands, Invoke


def make_app() -> TyperDI:
    app = TyperDI()

    # A second command keeps Typer from collapsing a single-command app.
    @app.command()
    def other() -> None: ...

    return app


def get_user(user: str = typer.Option("guest", "--user", "-u")) -> str:
    return user.upper()


def get_greeting(
    user: Annotated[str, Depends(get_user)],
    loud: bool = typer.Option(False, "--loud"),  # noqa: FBT001
) -> str:
    greeting = f"hi {user}"

    return greeting + "!" if loud else greeting


def make_greet_app(received: dict[str, object]) -> TyperDI:
    app = make_app()

    @command(app, aliases=("g",))
    def greet(name: str, greeting: Annotated[str, Depends(get_greeting)], **numbers: int) -> None:
        received.update(name=name, greeting=greeting, numbers=numbers)

    return app


class TestTyperDI:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            (
                ("greet", "Abdullah", "--num1", "10"),
                {"name": "Abdullah", "greeting": "hi GUEST", "numbers": {"num1": 10}},
            ),
            (
                ("greet", "Abdullah", "--user", "bob", "--num1", "10", "--loud"),
                {"name": "Abdullah", "greeting": "hi BOB!", "numbers": {"num1": 10}},
            ),
            (
                ("greet", "--num1", "10", "-u", "bob", "Abdullah", "--loud", "--num2", "20"),
                {"name": "Abdullah", "greeting": "hi BOB!", "numbers": {"num1": 10, "num2": 20}},
            ),
            (
                ("greet", "--user=al", "--num1=1", "Abdullah"),
                {"name": "Abdullah", "greeting": "hi AL", "numbers": {"num1": 1}},
            ),
            (
                ("g", "Abdullah", "--num1", "10"),
                {"name": "Abdullah", "greeting": "hi GUEST", "numbers": {"num1": 10}},
            ),
        ],
    )
    def test_resolves_dependencies_and_extra_options(
        self,
        invoke: Invoke,
        args: tuple[str, ...],
        expected: dict[str, object],
    ) -> None:
        received: dict[str, object] = {}

        result = invoke(make_greet_app(received), *args)

        assert result.exit_code == 0, result.output
        assert received == expected

    def test_dependency_options_are_not_collected(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        result = invoke(make_greet_app(received), "greet", "Abdullah", "--user", "bob")

        assert result.exit_code == 0, result.output
        assert received["numbers"] == {}

    def test_help_lists_dependency_options(self, invoke: Invoke) -> None:
        result = invoke(make_greet_app({}), "greet", "--help")

        assert result.exit_code == 0
        assert "--user" in result.output
        assert "--loud" in result.output
        assert "numbers" not in result.output

    def test_rejects_invalid_extra_value(self, invoke: Invoke) -> None:
        result = invoke(make_greet_app({}), "greet", "Abdullah", "--num1", "abc")

        assert result.exit_code == 2
        assert "Input should be a valid integer" in result.output

    def test_rejects_option_named_after_dependency_argument(self, invoke: Invoke) -> None:
        app = make_app()

        def get_db(db_path: str) -> str:
            return db_path

        @command(app)
        def query(db: Annotated[str, Depends(get_db)], **filters: str) -> None: ...

        result = invoke(app, "query", "main.db", "--db-path", "other.db")

        assert result.exit_code == 2
        assert "clashes with a declared parameter" in result.output

    def test_depends_as_default_value(self, invoke: Invoke) -> None:
        app = make_app()
        received: dict[str, object] = {}

        @command(app)
        def show(user: str = Depends(get_user), **filters: str) -> None:
            received.update(user=user, filters=filters)

        result = invoke(app, "show", "--role", "admin", "-u", "bob")

        assert result.exit_code == 0, result.output
        assert received == {"user": "BOB", "filters": {"role": "admin"}}

    def test_works_with_ascii_banner(self, invoke: Invoke) -> None:
        app = make_app()
        received: dict[str, object] = {}

        @command(app, ascii_name="Users")
        def users(user: Annotated[str, Depends(get_user)], **filters: str) -> None:
            """Manage users."""
            received.update(user=user, filters=filters)

        result = invoke(app, "users", "--role", "admin")

        assert result.exit_code == 0, result.output
        assert received == {"user": "GUEST", "filters": {"role": "admin"}}

    def test_registers_aliases(self, get_commands: GetCommands) -> None:
        commands = get_commands(make_greet_app({}))

        assert {"greet", "g", "greet (g)"} <= commands.keys()

    def test_returns_function_unchanged(self) -> None:
        app = make_app()

        def total(**numbers: int) -> int:
            return sum(numbers.values())

        assert command(app)(total) is total
        assert total(a=1, b=2) == 3


class TestClassGroup:
    def test_depends_in_init_and_method(self, invoke: Invoke) -> None:
        app = make_app()

        class Users:
            def __init__(self, user: Annotated[str, Depends(get_user)]) -> None:
                self.user = user

            @command(aliases=("h",))
            def hello(self, greeting: Annotated[str, Depends(get_greeting)], **extra: int) -> None:
                typer.echo(f"{self.user} | {greeting} | {extra}")

        add_typer(app, Users)

        result = invoke(app, "users", "h", "-u", "bob", "--loud", "--n", "1")

        assert result.exit_code == 0, result.output
        assert result.output == "BOB | hi BOB! | {'n': 1}\n"
