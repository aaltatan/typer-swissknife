"""`add_typer` with a class whose methods are marked by `command()` without an app."""

from typing import Any

import pytest
import typer
from typer_swissknife import add_typer, command, render_ascii_art

from .conftest import GetCommands, Invoke


def make_app() -> typer.Typer:
    app = typer.Typer()

    # A second command keeps Typer from collapsing a single-command app.
    @app.command()
    def other() -> None: ...

    return app


class Files:
    """Work with files."""

    calls: list[Any] = []  # noqa: RUF012

    version = "1.0"

    @command()
    def copy(self, src: str, dst: str) -> None:
        """Copy a file."""
        self.calls.append(("copy", src, dst))

    @command(name="list", aliases=("ls", "l"), help="List files.")
    def get_all(self) -> None:
        self.calls.append(("list",))

    @command(hidden=True)
    def debug_dump(self) -> None:
        self.calls.append(("debug",))

    @command()
    def run_all(self) -> None:
        self.helper()

    def helper(self) -> None:
        self.calls.append(("helper",))

    @property
    def size(self) -> int:
        raise AssertionError  # pragma: no cover - a property must never be evaluated

    @staticmethod
    @command()
    def clean() -> None:
        Files.calls.append(("clean",))

    @classmethod
    @command()
    def info(cls) -> None:
        cls.calls.append(("info", cls.__name__))


@pytest.fixture(autouse=True)
def clear_calls() -> None:
    Files.calls.clear()


class TestRegistration:
    def test_only_marked_methods_are_commands(self, get_commands: GetCommands) -> None:
        app = make_app()
        sub_app = add_typer(app, Files)

        assert set(get_commands(sub_app)) == {
            "copy",
            "list",
            "ls",
            "l",
            "list (ls, l)",
            "debug-dump",
            "run-all",
            "clean",
            "info",
        }

    def test_returns_built_sub_app(self) -> None:
        sub_app = add_typer(make_app(), Files)

        assert isinstance(sub_app, typer.Typer)

    def test_returns_given_typer_sub_app(self) -> None:
        sub_app = typer.Typer()

        assert add_typer(make_app(), sub_app, name="x") is sub_app

    def test_name_and_help_from_class(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Files)

        result = invoke(app, "--help")

        assert "files" in result.output
        assert "Work with files." in result.output

    @pytest.mark.parametrize(
        ("class_name", "expected"),
        [
            ("Files", "files"),
            ("UserRoles", "user-roles"),
            ("HTTPServer", "http-server"),
            ("Db2Tools", "db2-tools"),
            ("snake_case", "snake-case"),
        ],
    )
    def test_kebab_case_class_name(
        self,
        get_commands: GetCommands,
        class_name: str,
        expected: str,
    ) -> None:
        def grant(self: object) -> None: ...

        grant.__qualname__ = f"{class_name}.grant"
        group = type(class_name, (), {"grant": command()(grant)})

        app = make_app()
        add_typer(app, group)

        assert expected in get_commands(app)

    def test_group_options(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Files, name="fs", aliases=("f",), ascii_name="Files")

        root_help = invoke(app, "--help").output
        group_help = invoke(app, "f", "--help").output

        assert "fs (f)" in root_help
        assert "Work with files." in group_help
        assert render_ascii_art("Files").splitlines()[0].strip() in group_help

    def test_help_lists_commands(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Files)

        output = invoke(app, "files", "--help").output

        assert "list (ls, l)" in output
        assert "List files." in output
        assert "Copy a file." in output
        assert "debug-dump" not in output
        assert "helper" not in output

    def test_undecorated_method_is_not_a_command(self, invoke: Invoke) -> None:
        app = make_app()
        add_typer(app, Files)

        result = invoke(app, "files", "helper")

        assert result.exit_code == 2
        assert "No such command" in result.output


class TestInvocation:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            (("copy", "a", "b"), ("copy", "a", "b")),
            (("ls",), ("list",)),
            (("debug-dump",), ("debug",)),
            (("run-all",), ("helper",)),
            (("clean",), ("clean",)),
            (("info",), ("info", "Files")),
        ],
    )
    @pytest.mark.parametrize("group", [Files, Files()], ids=["class", "instance"])
    def test_runs_commands(
        self,
        invoke: Invoke,
        group: object,
        args: tuple[str, ...],
        expected: tuple[str, ...],
    ) -> None:
        app = make_app()
        add_typer(app, group)

        result = invoke(app, "files", *args)

        assert result.exit_code == 0, result.output
        assert Files.calls == [expected]

    def test_instance_is_used_as_is(self, invoke: Invoke) -> None:
        class Db:
            def __init__(self, url: str) -> None:
                self.url = url

            @command()
            def show(self) -> None:
                typer.echo(self.url)

        app = make_app()
        add_typer(app, Db("sqlite://"))

        result = invoke(app, "db", "show")

        assert result.exit_code == 0, result.output
        assert result.output.strip() == "sqlite://"

    def test_marked_method_still_works_as_method(self) -> None:
        files = Files()
        files.copy("a", "b")

        assert Files.calls == [("copy", "a", "b")]

    def test_extra_options_on_method(self, invoke: Invoke) -> None:
        received: dict[str, Any] = {}

        class Calc:
            @command()
            def add(self, label: str, **numbers: int) -> None:
                received.update(label=label, numbers=numbers)

        app = make_app()
        add_typer(app, Calc)

        result = invoke(app, "calc", "add", "--a", "1", "total", "--b=2")

        assert result.exit_code == 0, result.output
        assert received == {"label": "total", "numbers": {"a": 1, "b": 2}}

    def test_nesting(self, invoke: Invoke) -> None:
        class Roles:
            @command()
            def grant(self, user: str) -> None:
                typer.echo(f"granted {user}")

        app = make_app()
        files_app = add_typer(app, Files, aliases=("f",))
        add_typer(files_app, Roles, aliases=("r",))

        result = invoke(app, "f", "r", "grant", "bob")

        assert result.exit_code == 0, result.output
        assert "granted bob" in result.output


class TestInheritance:
    def test_base_commands_first_and_undecorated_override_removes(
        self,
        get_commands: GetCommands,
    ) -> None:
        class Service:
            @command()
            def start(self) -> None: ...

            @command()
            def stop(self) -> None: ...

        class Web(Service):
            """Web server."""

            @command()
            def reload(self) -> None: ...

            def stop(self) -> None: ...

        sub_app = add_typer(make_app(), Web)

        assert list(get_commands(sub_app)) == ["start", "reload"]


class TestInitInjection:
    def test_init_parameters_become_options(self, invoke: Invoke) -> None:
        created: list[str] = []

        class Db:
            def __init__(self, url: str = typer.Option("sqlite://", "--url")) -> None:
                created.append(url)
                self.url = url

            @command()
            def show(self, table: str, limit: int = 10) -> None:
                typer.echo(f"{self.url} {table} {limit}")

        app = make_app()
        add_typer(app, Db)

        assert created == []

        help_output = invoke(app, "db", "show", "--help").output
        result = invoke(app, "db", "show", "users", "--url", "pg://")

        assert created == ["pg://"]
        assert "--url" in help_output
        assert result.exit_code == 0, result.output
        assert result.output.strip() == "pg:// users 10"

    def test_init_without_default_before_method_default(self, invoke: Invoke) -> None:
        class Db:
            def __init__(self, url: str = "x") -> None:
                self.url = url

            @command()
            def show(self, table: str) -> None:
                typer.echo(f"{self.url} {table}")

        app = make_app()
        add_typer(app, Db)

        result = invoke(app, "db", "show", "users")

        assert result.exit_code == 0, result.output
        assert result.output.strip() == "x users"

    def test_clash_with_init_parameter(self) -> None:
        class Clash:
            def __init__(self, name: str) -> None: ...

            @command()
            def greet(self, name: str) -> None: ...

        msg = r"Clash.greet parameter 'name' clashes with Clash.__init__"

        with pytest.raises(ValueError, match=msg):
            add_typer(make_app(), Clash)

    def test_rejects_var_positional_in_init(self) -> None:
        class Bad:
            def __init__(self, *args: str) -> None: ...

            @command()
            def run(self) -> None: ...

        with pytest.raises(ValueError, match=r"Bad.__init__ parameter 'args' cannot be"):
            add_typer(make_app(), Bad)

    def test_rejects_var_keyword_in_init(self) -> None:
        class Bad:
            def __init__(self, **kwargs: str) -> None: ...

            @command()
            def run(self) -> None: ...

        with pytest.raises(ValueError, match=r"Bad.__init__ parameter 'kwargs' cannot be"):
            add_typer(make_app(), Bad)

    def test_rejects_positional_only_method_parameter(self) -> None:
        class Bad:
            @command()
            def run(self, value: str, /) -> None: ...

        with pytest.raises(ValueError, match=r"Bad.run parameter 'value' cannot be"):
            add_typer(make_app(), Bad)


class TestErrors:
    def test_class_without_marked_methods(self) -> None:
        class Empty:
            def helper(self) -> None: ...

        with pytest.raises(ValueError, match="Empty has no methods decorated with @command"):
            add_typer(make_app(), Empty)

    def test_command_without_app_on_nested_function(self) -> None:
        with pytest.raises(TypeError, match="can only decorate methods"):

            @command()
            def fn() -> None: ...

    def test_command_without_app_on_module_function(self) -> None:
        def fn() -> None: ...

        fn.__qualname__ = "fn"

        with pytest.raises(TypeError, match="can only decorate methods"):
            command()(fn)
