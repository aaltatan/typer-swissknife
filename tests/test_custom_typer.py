"""Typer subclasses with their own default `cls`, like `django_typer.management.Typer`."""

from typing import Any

import typer
from typer.core import TyperCommand, TyperGroup
from typer_swissknife import add_typer, command

from .conftest import GetCommands, Invoke


class AppCommand(TyperCommand):
    pass


class AppGroup(TyperGroup):
    pass


class AppTyper(typer.Typer):
    """Like django-typer: `cls` defaults to the app's own classes, and must not be `None`."""

    def command(
        self, name: str | None = None, *, cls: type[TyperCommand] = AppCommand, **kwargs: Any
    ) -> Any:  # type: ignore[override]
        assert issubclass(cls, AppCommand)

        return super().command(name, cls=cls, **kwargs)

    def add_typer(
        self, typer_instance: typer.Typer, *, cls: type[TyperGroup] = AppGroup, **kwargs: Any
    ) -> None:  # type: ignore[override]
        assert issubclass(cls, AppGroup)

        super().add_typer(typer_instance, cls=cls, **kwargs)


def make_app() -> AppTyper:
    app = AppTyper()

    # A second command keeps Typer from collapsing a single-command app.
    @app.command()
    def other() -> None: ...

    return app


class TestAppDefaultClasses:
    def test_command_uses_app_default_class(
        self, invoke: Invoke, get_commands: GetCommands
    ) -> None:
        app = make_app()

        @command(app, aliases=("h",))
        def hello(name: str) -> None:
            typer.echo(f"hello {name}")

        assert invoke(app, "h", "bob").output == "hello bob\n"
        assert all(isinstance(cmd, AppCommand) for cmd in get_commands(app).values())

    def test_extra_options_subclass_app_default_class(
        self, invoke: Invoke, get_commands: GetCommands
    ) -> None:
        app = make_app()

        @command(app)
        def tag(**tags: int) -> None:
            typer.echo(tags)

        assert invoke(app, "tag", "--a", "1").output == "{'a': 1}\n"
        assert isinstance(get_commands(app)["tag"], AppCommand)

    def test_add_typer_uses_app_default_class(self, invoke: Invoke) -> None:
        app = make_app()

        class Stock:
            @command(aliases=("l",))
            def list_items(self) -> None:
                typer.echo("listed")

        add_typer(app, Stock, aliases=("s",))

        assert invoke(app, "s", "l").output == "listed\n"

    def test_add_typer_passes_explicit_class(self, get_commands: GetCommands) -> None:
        class MyGroup(AppGroup):
            pass

        app = make_app()
        sub_app = AppTyper(name="stock")

        @sub_app.command()
        def show() -> None: ...

        add_typer(app, sub_app, cls=MyGroup)

        assert isinstance(get_commands(app)["stock"], MyGroup)

    def test_pass_through_override_keeps_default_class(self, get_commands: GetCommands) -> None:
        class PassThrough(AppTyper):
            """Like `typer_di.TyperDI`, whose `command(*args, **kwargs)` hides the default."""

            def command(self, *args: Any, **kwargs: Any) -> Any:  # type: ignore[override]
                return super().command(*args, **kwargs)

        app = PassThrough()

        @app.command()
        def other() -> None: ...

        @command(app)
        def tag(**tags: int) -> None: ...

        assert isinstance(get_commands(app)["tag"], AppCommand)

    def test_instance_commands_are_not_bound_methods(self) -> None:
        # django-typer passes its own command as `self` to anything with `__func__`.
        class Prices:
            @command()
            def show(self) -> None: ...

        sub_app = add_typer(make_app(), Prices())

        assert all(not hasattr(info.callback, "__func__") for info in sub_app.registered_commands)
