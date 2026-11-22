import pytest
import typer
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
        def some_command(**options) -> None:  # noqa: ANN003
            received.update(options)

        assert invoke(app, "some-command", "--x", "-5").exit_code == 0
        assert received == {"x": "-5"}
        assert invoke(app, "some-command", "-h").exit_code == 0

    @pytest.mark.parametrize(
        ("args", "error"),
        [
            (("--num1", "abc"), "is not a valid integer"),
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
