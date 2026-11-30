"""`add_typer` with a class on a `typer_di.TyperDI` app, in methods and in `__init__`."""

from typing import Annotated, Any

import typer
from typer_di import Depends, TyperDI
from typer_swissknife import add_typer, command

from .conftest import Invoke


def make_app() -> TyperDI:
    app = TyperDI()

    # A second command keeps Typer from collapsing a single-command app.
    @app.command()
    def other() -> None: ...

    return app


def get_user(user: str = typer.Option("guest", "--user", "-u")) -> str:
    return user.upper()


class FakeSession:
    def __init__(self, url: str) -> None:
        self.url = url


def get_session(db_url: str = typer.Option("sqlite://", "--db-url")) -> FakeSession:
    return FakeSession(db_url)


class Users:
    """Manage users."""

    received: dict[str, Any] = {}  # noqa: RUF012

    @command(name="list", aliases=("ls",))
    def get_all(self, user: Annotated[str, Depends(get_user)], **filters: str) -> None:
        self.received.update(user=user, filters=filters)

    @command()
    def show(self, user_id: int, user: str = Depends(get_user)) -> None:
        self.received.update(user_id=user_id, user=user)


class Accounts:
    """Accounts with an injected session."""

    received: dict[str, Any] = {}  # noqa: RUF012

    def __init__(
        self,
        session: Annotated[FakeSession, Depends(get_session)],
        current_user: Annotated[str, Depends(get_user)],
    ) -> None:
        self.session = session
        self.current_user = current_user

    @command()
    def add(self, name: str, **fields: str) -> None:
        self.received.update(
            url=self.session.url,
            by=self.current_user,
            name=name,
            fields=fields,
        )


class TestMethodDependencies:
    def test_sub_app_keeps_app_type(self) -> None:
        assert isinstance(add_typer(make_app(), Users), TyperDI)

    def test_resolves_dependency_and_extra_options(self, invoke: Invoke) -> None:
        Users.received.clear()
        app = make_app()
        add_typer(app, Users)

        result = invoke(app, "users", "ls", "-u", "bob", "--role", "admin")

        assert result.exit_code == 0, result.output
        assert Users.received == {"user": "BOB", "filters": {"role": "admin"}}

    def test_depends_as_default(self, invoke: Invoke) -> None:
        Users.received.clear()
        app = make_app()
        add_typer(app, Users())

        result = invoke(app, "users", "show", "7")

        assert result.exit_code == 0, result.output
        assert Users.received == {"user_id": 7, "user": "GUEST"}

    def test_help_lists_dependency_options(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Users)

        output = invoke(app, "users", "ls", "--help").output

        assert "--user" in output
        assert "filters" not in output


class TestInitDependencies:
    def test_injects_into_init(self, invoke: Invoke) -> None:
        Accounts.received.clear()
        app = make_app()
        add_typer(app, Accounts)

        args = ("add", "bob", "--db-url", "pg://", "-u", "al", "--email", "b@x")
        result = invoke(app, "accounts", *args)

        assert result.exit_code == 0, result.output
        assert Accounts.received == {
            "url": "pg://",
            "by": "AL",
            "name": "bob",
            "fields": {"email": "b@x"},
        }

    def test_help_lists_init_dependency_options(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Accounts)

        output = invoke(app, "accounts", "add", "--help").output

        assert "--db-url" in output
        assert "--user" in output
