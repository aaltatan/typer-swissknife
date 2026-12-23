import enum
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import typer
from typer.core import TyperCommand
from typer.testing import Result
from typer_swissknife import command, render_ascii_art

from .conftest import GetCommands, Invoke


def make_app(markup_mode: str | None = "rich") -> typer.Typer:
    app = typer.Typer(rich_markup_mode=markup_mode)  # type: ignore[arg-type]

    # A second command keeps Typer from collapsing a single-command app.
    @app.command()
    def other() -> None: ...

    return app


def assert_banner_intact(output: str, title: str) -> None:
    """Assert that every line of the banner appears on its own output line."""
    output_lines = [line.strip() for line in output.splitlines()]
    for art_line in render_ascii_art(title).splitlines():
        if art_line.strip():
            assert art_line.strip() in output_lines


class TestNames:
    def test_derives_name_from_function(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app)
        def list_items() -> None: ...

        assert "list-items" in get_commands(app)

    def test_uses_custom_name(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="ls-all")
        def list_items() -> None: ...

        assert "ls-all" in get_commands(app)
        assert "list-items" not in get_commands(app)

    def test_returns_function_unchanged(self) -> None:
        app = make_app()

        def list_items() -> str:
            return "ok"

        assert command(app)(list_items) is list_items
        assert list_items() == "ok"


class TestAliases:
    def test_registers_name_and_aliases_as_hidden(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="list", aliases=("ls", "l"))
        def list_items() -> None: ...

        commands = get_commands(app)
        assert commands["list"].hidden
        assert commands["ls"].hidden
        assert commands["l"].hidden
        assert not commands["list (ls, l)"].hidden

    @pytest.mark.parametrize("args", [["list", "x"], ["ls", "x"], ["l", "x"]])
    def test_name_and_aliases_are_callable(self, invoke: Invoke, args: list[str]) -> None:
        app = make_app()

        @command(app, name="list", aliases=("ls", "l"))
        def list_items(item: str) -> None:
            typer.echo(f"listing {item}")

        result = invoke(app, *args)

        assert result.exit_code == 0, result.output
        assert result.output == "listing x\n"

    def test_help_shows_one_entry_with_aliases(self, invoke: Invoke) -> None:
        app = make_app()

        @command(app, name="list", aliases=("ls",))
        def list_items() -> None:
            """List items."""

        output = invoke(app, "--help").output

        assert "list (ls)" in output
        assert "List items." in output
        assert output.count("List items.") == 1

    def test_accepts_generator(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="list", aliases=(alias for alias in ("ls",)))
        def list_items() -> None: ...

        assert {"list", "ls", "list (ls)"} <= get_commands(app).keys()

    def test_accepts_single_string(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="list", aliases="ls")
        def list_items() -> None: ...

        commands = get_commands(app)
        assert "list (ls)" in commands
        assert "l" not in commands

    def test_empty_aliases_registers_plain_command(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="list", aliases=())
        def list_items() -> None: ...

        commands = get_commands(app)
        assert not commands["list"].hidden
        assert set(commands) == {"other", "list"}

    def test_hidden_hides_display_entry(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="list", aliases=("ls",), hidden=True)
        def list_items() -> None: ...

        assert all(cmd.hidden for name, cmd in get_commands(app).items() if name != "other")

    def test_rejects_empty_alias(self) -> None:
        app = make_app()

        with pytest.raises(ValueError, match="must not be empty"):
            command(app, aliases=("",))(lambda: None)


class TestAsciiName:
    @pytest.mark.parametrize("markup_mode", ["rich", "markdown", None])
    def test_help_page_shows_banner_and_body(self, invoke: Invoke, markup_mode: str | None) -> None:
        app = make_app(markup_mode)

        @command(app, name="users", ascii_name="Users", help="Manage users.")
        def users() -> None: ...

        result = invoke(app, "users", "--help")

        assert result.exit_code == 0, result.output
        assert_banner_intact(result.output, "Users")
        assert "Manage users." in result.output
        assert "```" not in result.output

    @pytest.mark.parametrize("markup_mode", ["rich", "markdown", None])
    def test_commands_list_shows_plain_help(self, invoke: Invoke, markup_mode: str | None) -> None:
        app = make_app(markup_mode)

        @command(app, name="users", ascii_name="Users", help="Manage users.\n\nLong details.")
        def users() -> None: ...

        output = invoke(app, "--help").output

        assert "Manage users." in output
        assert "Long details." not in output
        assert render_ascii_art("Users").splitlines()[0].strip() not in output

    def test_uses_docstring_as_body(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="users", ascii_name="Users")
        def users() -> None:
            """Manage users."""

        cmd = get_commands(app)["users"]
        assert cmd.help is not None
        assert cmd.help.endswith("\n\nManage users.")
        assert cmd.short_help == "Manage users."

    def test_without_body_shows_blank_short_help(self, invoke: Invoke) -> None:
        app = make_app()

        @command(app, name="users", ascii_name="Users")
        def users() -> None: ...

        output = invoke(app, "--help").output

        assert "users" in output
        assert render_ascii_art("Users").splitlines()[0].strip() not in output

    def test_keeps_explicit_short_help(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app, name="users", ascii_name="Users", help="Manage users.", short_help="Users!")
        def users() -> None: ...

        assert get_commands(app)["users"].short_help == "Users!"

    def test_applies_to_aliases(self, invoke: Invoke) -> None:
        app = make_app()

        @command(app, name="users", aliases=("u",), ascii_name="Users")
        def users() -> None: ...

        assert_banner_intact(invoke(app, "u", "--help").output, "Users")

    def test_uses_given_font(self, get_commands: GetCommands) -> None:
        app = make_app(None)

        @command(app, name="users", ascii_name="Users", ascii_font="standard")
        def users() -> None: ...

        assert get_commands(app)["users"].help == "\b\n" + render_ascii_art(
            "Users", font="standard"
        )


class TestPassThrough:
    def test_without_ascii_keeps_typer_help_defaults(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(app)
        def users() -> None:
            """Manage users.

            Long details.
            """

        cmd = get_commands(app)["users"]
        assert cmd.help == "Manage users.\n\nLong details."
        assert cmd.short_help is None

    def test_forwards_command_settings(self, get_commands: GetCommands) -> None:
        app = make_app()

        @command(
            app,
            name="users",
            aliases=("u",),
            help="Manage users.",
            epilog="The end.",
            no_args_is_help=True,
            deprecated=True,
            add_help_option=False,
            context_settings={"max_content_width": 120},
        )
        def users(name: str) -> None: ...

        for cmd_name in ("users", "u", "users (u)"):
            cmd = get_commands(app)[cmd_name]
            assert cmd.help == "Manage users."
            assert cmd.epilog == "The end."
            assert cmd.no_args_is_help
            assert cmd.deprecated
            assert not cmd.add_help_option
            assert cmd.context_settings == {"max_content_width": 120}


class TestExtraOptions:
    def make(self, received: dict[str, object]) -> typer.Typer:
        app = make_app()

        @command(app)
        def some_command(name: str, **options: int) -> None:
            received.update(name=name, options=options)

        return app

    @pytest.mark.parametrize(
        "args",
        [("--num1", "10", "--num-2", "20"), ("--num1=10", "--num-2=20")],
    )
    def test_collects_undeclared_options(self, invoke: Invoke, args: tuple[str, ...]) -> None:
        received: dict[str, object] = {}

        result = invoke(self.make(received), "some-command", "Abdullah", *args)

        assert result.exit_code == 0, result.output
        assert received == {"name": "Abdullah", "options": {"num1": 10, "num_2": 20}}

    def test_works_without_extra_options(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        result = invoke(self.make(received), "some-command", "Abdullah")

        assert result.exit_code == 0, result.output
        assert received == {"name": "Abdullah", "options": {}}

    def test_keeps_strings_without_annotation_and_user_context_settings(self, invoke: Invoke) -> None:
        app = make_app()
        received: dict[str, object] = {}

        @command(app, context_settings={"help_option_names": ["-h"]})
        def some_command(**options) -> None:  # type: ignore[no-untyped-def]  # noqa: ANN003
            received.update(options)

        assert invoke(app, "some-command", "--x", "-5").exit_code == 0
        assert received == {"x": "-5"}
        assert invoke(app, "some-command", "-h").exit_code == 0

    @pytest.mark.parametrize(
        ("args", "error"),
        [
            (("--num1", "abc"), "Input should be a valid integer"),
            (("--num1",), "requires a value"),
            (("--num1", "--num2", "2"), "requires a value"),
            (("stray",), "unexpected extra argument"),
            (("--", "1"), "unexpected extra argument"),
            (("--1x", "1"), "Invalid option name"),
            (("--name", "5"), "clashes with a declared parameter"),
        ],
    )
    def test_rejects_bad_input(self, invoke: Invoke, args: tuple[str, ...], error: str) -> None:
        result = invoke(self.make({}), "some-command", "Abdullah", *args)

        assert result.exit_code == 2
        assert error in result.output


class Color(enum.Enum):
    RED = "red"
    GREEN = "green"


def run_command(invoke: Invoke, fn: Callable[..., Any], *args: str, **options: Any) -> Result:
    """Register `fn` with `command` on a fresh app and invoke it with `args`."""
    app = make_app()
    command(app, **options)(fn)

    return invoke(app, *args)


class TestExtraOptionTypes:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [("true", True), ("yes", True), ("1", True), ("false", False), ("no", False), ("off", False)],
    )
    def test_converts_bool(self, invoke: Invoke, value: str, expected: bool) -> None:  # noqa: FBT001
        received: dict[str, object] = {}

        def flags(**options: bool) -> None:
            received.update(options)

        result = run_command(invoke, flags, "flags", "--debug", value)

        assert result.exit_code == 0, result.output
        assert received == {"debug": expected}

    def test_rejects_invalid_bool(self, invoke: Invoke) -> None:
        def flags(**options: bool) -> None: ...

        result = run_command(invoke, flags, "flags", "--debug", "maybe")

        assert result.exit_code == 2
        assert "Input should be a valid boolean" in result.output

    def test_converts_float(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def scale(**factors: float) -> None:
            received.update(factors)

        result = run_command(invoke, scale, "scale", "--x", "1.5", "--y", "2")

        assert result.exit_code == 0, result.output
        assert received == {"x": 1.5, "y": 2.0}

    def test_keeps_explicit_str(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def tag(**labels: str) -> None:
            received.update(labels)

        result = run_command(invoke, tag, "tag", "--tier", "2", "--env", "prod")

        assert result.exit_code == 0, result.output
        assert received == {"tier": "2", "env": "prod"}

    def test_converts_enum_by_value(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def paint(**colors: Color) -> None:
            received.update(colors)

        result = run_command(invoke, paint, "paint", "--wall", "red", "--door", "green")

        assert result.exit_code == 0, result.output
        assert received == {"wall": Color.RED, "door": Color.GREEN}

    def test_rejects_unknown_enum_value(self, invoke: Invoke) -> None:
        def paint(**colors: Color) -> None: ...

        result = run_command(invoke, paint, "paint", "--wall", "blue")

        assert result.exit_code == 2
        assert "Input should be 'red' or 'green'" in result.output

    def test_converts_with_any_callable(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def export(**paths: Path) -> None:
            received.update(paths)

        result = run_command(invoke, export, "export", "--out", "report.txt")

        assert result.exit_code == 0, result.output
        assert received == {"out": Path("report.txt")}


class TestExtraOptionValues:
    def collect(self, invoke: Invoke, *args: str) -> dict[str, object]:
        received: dict[str, object] = {}

        def config(**settings: str) -> None:
            received.update(settings)

        result = run_command(invoke, config, "config", *args)

        assert result.exit_code == 0, result.output

        return received

    def test_accepts_negative_numbers_as_values(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def move(**offsets: int) -> None:
            received.update(offsets)

        result = run_command(invoke, move, "move", "--dx", "-5", "--dy=-3")

        assert result.exit_code == 0, result.output
        assert received == {"dx": -5, "dy": -3}

    def test_splits_only_on_first_equals_sign(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--filter=name=bob") == {"filter": "name=bob"}

    def test_accepts_empty_value_with_equals_sign(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--prefix=") == {"prefix": ""}

    def test_accepts_value_with_spaces(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--title", "Hello World") == {"title": "Hello World"}

    def test_last_repeated_option_wins(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--env", "dev", "--env", "prod") == {"env": "prod"}

    def test_mixes_both_forms(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--a", "1", "--b=2", "--c", "3") == {"a": "1", "b": "2", "c": "3"}

    def test_keeps_underscores_and_python_keywords(self, invoke: Invoke) -> None:
        assert self.collect(invoke, "--page_size", "5", "--class", "x") == {"page_size": "5", "class": "x"}

    def test_rejects_empty_value_for_int(self, invoke: Invoke) -> None:
        def move(**offsets: int) -> None: ...

        result = run_command(invoke, move, "move", "--dx=")

        assert result.exit_code == 2
        assert "Input should be a valid integer" in result.output

    @pytest.mark.parametrize("arg", ["-x", "-"])
    def test_rejects_short_options(self, invoke: Invoke, arg: str) -> None:
        def config(**settings: str) -> None: ...

        result = run_command(invoke, config, "config", arg, "1")

        assert result.exit_code == 2
        assert "unexpected extra argument" in result.output

    def test_rejects_name_with_invalid_characters(self, invoke: Invoke) -> None:
        def config(**settings: str) -> None: ...

        result = run_command(invoke, config, "config", "--a.b", "1")

        assert result.exit_code == 2
        assert "Invalid option name" in result.output


class TestExtraOptionScenarios:
    def test_works_with_declared_options(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def deploy(env: str, replicas: int = typer.Option(1), **labels: str) -> None:
            received.update(env=env, replicas=replicas, labels=labels)

        result = run_command(invoke, deploy, "deploy", "prod", "--replicas", "3", "--team", "core")

        assert result.exit_code == 0, result.output
        assert received == {"env": "prod", "replicas": 3, "labels": {"team": "core"}}

    def test_declared_option_keeps_its_default(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def deploy(replicas: int = typer.Option(1), **labels: str) -> None:
            received.update(replicas=replicas, labels=labels)

        result = run_command(invoke, deploy, "deploy", "--team", "core")

        assert result.exit_code == 0, result.output
        assert received == {"replicas": 1, "labels": {"team": "core"}}

    def test_works_with_context_parameter(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def show(ctx: typer.Context, **options: int) -> None:
            received.update(name=ctx.info_name, options=options)

        result = run_command(invoke, show, "show", "--x", "4")

        assert result.exit_code == 0, result.output
        assert received == {"name": "show", "options": {"x": 4}}

    @pytest.mark.parametrize("called_as", ["list", "ls", "l"])
    def test_works_through_aliases(self, invoke: Invoke, called_as: str) -> None:
        received: dict[str, object] = {}

        def list_items(**filters: str) -> None:
            received.update(filters)

        result = run_command(invoke, list_items, called_as, "--owner", "me", name="list", aliases=("ls", "l"))

        assert result.exit_code == 0, result.output
        assert received == {"owner": "me"}

    def test_works_with_ascii_banner(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def users(**filters: str) -> None:
            """Manage users."""
            received.update(filters)

        result = run_command(invoke, users, "users", "--role", "admin", ascii_name="Users")

        assert result.exit_code == 0, result.output
        assert received == {"role": "admin"}

    def test_help_lists_only_declared_parameters(self, invoke: Invoke) -> None:
        def greet(name: str, **extra_options: int) -> None: ...

        result = run_command(invoke, greet, "greet", "--help")

        assert result.exit_code == 0
        assert "name" in result.output.lower()
        assert "extra" not in result.output.lower()

    def test_command_without_kwargs_still_rejects_unknown_options(self, invoke: Invoke) -> None:
        def greet(name: str) -> None: ...

        result = run_command(invoke, greet, "greet", "Abdullah", "--num1", "10")

        assert result.exit_code == 2
        assert "No such option" in result.output

    def test_other_commands_are_not_affected(self, invoke: Invoke) -> None:
        app = make_app()

        @command(app)
        def greet(**options: int) -> None: ...

        result = invoke(app, "other", "--num1", "10")

        assert result.exit_code == 2
        assert "No such option" in result.output

    def test_user_context_settings_win(self, invoke: Invoke) -> None:
        def greet(name: str, **options: int) -> None: ...

        result = run_command(
            invoke,
            greet,
            "greet",
            "Abdullah",
            "--num1",
            "10",
            context_settings={"ignore_unknown_options": False},
        )

        assert result.exit_code == 2
        assert "No such option" in result.output

    def test_decorated_function_can_be_called_directly(self) -> None:
        app = make_app()

        @command(app)
        def total(**numbers: int) -> int:
            return sum(numbers.values())

        assert total(a=1, b=2) == 3


class TestExtraOptionOrder:
    def greet(self, invoke: Invoke, *args: str, **options: Any) -> tuple[Result, dict[str, object]]:
        received: dict[str, object] = {}

        def greet(name: str, **numbers: int) -> None:
            received.update(name=name, numbers=numbers)

        return run_command(invoke, greet, "greet", *args, **options), received

    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            (("--num1", "10", "Abdullah"), {"num1": 10}),
            (("--num1=10", "Abdullah"), {"num1": 10}),
            (("--num1", "10", "--", "Abdullah"), {"num1": 10}),
            (("--num1", "10", "Abdullah", "--num2", "20"), {"num1": 10, "num2": 20}),
            (("--num1", "10", "--num2", "20", "Abdullah"), {"num1": 10, "num2": 20}),
        ],
    )
    def test_accepts_extra_options_before_arguments(
        self,
        invoke: Invoke,
        args: tuple[str, ...],
        expected: dict[str, int],
    ) -> None:
        result, received = self.greet(invoke, *args)

        assert result.exit_code == 0, result.output
        assert received == {"name": "Abdullah", "numbers": expected}

    def test_accepts_negative_value_before_arguments(self, invoke: Invoke) -> None:
        result, received = self.greet(invoke, "--num1", "-5", "Abdullah")

        assert result.exit_code == 0, result.output
        assert received == {"name": "Abdullah", "numbers": {"num1": -5}}

    def test_missing_value_before_arguments_is_an_error(self, invoke: Invoke) -> None:
        result, _ = self.greet(invoke, "--num1", "--num2", "2", "Abdullah")

        assert result.exit_code == 2
        assert "requires a value" in result.output

    def test_stray_argument_is_reported_before_extra_options(self, invoke: Invoke) -> None:
        result, _ = self.greet(invoke, "Abdullah", "stray", "--num1")

        assert result.exit_code == 2
        assert "unexpected extra argument (stray)" in result.output

    @pytest.mark.parametrize(
        "args",
        [
            ("--replicas", "3", "--team", "core", "prod"),
            ("--replicas=3", "--team", "core", "prod"),
            ("-r", "3", "--team", "core", "prod"),
            ("--team", "core", "-r", "3", "prod"),
        ],
    )
    def test_keeps_declared_option_values(self, invoke: Invoke, args: tuple[str, ...]) -> None:
        received: dict[str, object] = {}

        def deploy(env: str, replicas: int = typer.Option(1, "--replicas", "-r"), **labels: str) -> None:
            received.update(env=env, replicas=replicas, labels=labels)

        result = run_command(invoke, deploy, "deploy", *args)

        assert result.exit_code == 0, result.output
        assert received == {"env": "prod", "replicas": 3, "labels": {"team": "core"}}

    def test_declared_option_value_may_start_with_dashes(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def note(title: str = typer.Option(""), **tags: str) -> None:
            received.update(title=title, tags=tags)

        result = run_command(invoke, note, "note", "--title", "--draft--", "--tag", "x")

        assert result.exit_code == 0, result.output
        assert received == {"title": "--draft--", "tags": {"tag": "x"}}

    @pytest.mark.parametrize("flag", ["--force", "--no-force"])
    def test_declared_flag_does_not_take_a_value(self, invoke: Invoke, flag: str) -> None:
        received: dict[str, object] = {}

        def deploy(env: str, force: bool = typer.Option(False, "--force/--no-force"), **labels: str) -> None:  # noqa: FBT001
            received.update(env=env, force=force, labels=labels)

        result = run_command(invoke, deploy, "deploy", flag, "--team", "core", "prod")

        assert result.exit_code == 0, result.output
        assert received == {"env": "prod", "force": flag == "--force", "labels": {"team": "core"}}

    def test_extra_options_alone_do_not_trigger_no_args_is_help(self, invoke: Invoke) -> None:
        received: dict[str, object] = {}

        def config(**settings: str) -> None:
            received.update(settings)

        result = run_command(invoke, config, "config", "--env", "prod", no_args_is_help=True)

        assert result.exit_code == 0, result.output
        assert received == {"env": "prod"}

    def test_keeps_custom_command_class(self, invoke: Invoke, get_commands: GetCommands) -> None:
        class MyCommand(TyperCommand):
            pass

        app = make_app()
        received: dict[str, object] = {}

        @command(app, cls=MyCommand)
        def greet(name: str, **numbers: int) -> None:
            received.update(name=name, numbers=numbers)

        result = invoke(app, "greet", "--num1", "10", "Abdullah")

        assert result.exit_code == 0, result.output
        assert received == {"name": "Abdullah", "numbers": {"num1": 10}}
        assert isinstance(get_commands(app)["greet"], MyCommand)


def test_any_annotation_keeps_strings(invoke: Invoke) -> None:
    received: dict[str, object] = {}

    def config(**settings: Any) -> None:
        received.update(settings)

    result = run_command(invoke, config, "config", "--tier", "2")

    assert result.exit_code == 0, result.output
    assert received == {"tier": "2"}
