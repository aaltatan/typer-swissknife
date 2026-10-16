import pytest
import typer
from typer.core import TyperGroup
from typer_swissknife import add_typer, render_ascii_art

from .conftest import GetCommands, Invoke


def make_apps(
    markup_mode: str | None = "rich",
    **sub_app_kwargs: object,
) -> tuple[typer.Typer, typer.Typer]:
    app = typer.Typer(rich_markup_mode=markup_mode)  # type: ignore[arg-type]
    sub_app = typer.Typer(**sub_app_kwargs)  # type: ignore[arg-type]

    @sub_app.command()
    def remove(item: str) -> None:
        typer.echo(f"removing {item}")

    @sub_app.command()
    def show() -> None: ...

    return app, sub_app


def first_banner_line(title: str) -> str:
    return render_ascii_art(title).splitlines()[0].strip()


class TestSettings:
    def test_registers_group_by_name(self, invoke: Invoke) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin")

        result = invoke(app, "admin", "remove", "x")

        assert result.exit_code == 0, result.output
        assert result.output == "removing x\n"

    def test_keeps_sub_app_settings(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(name="admin", help="Admin commands.", no_args_is_help=True)
        add_typer(app, sub_app)

        group = get_commands(app)["admin"]
        assert group.help == "Admin commands."
        assert group.no_args_is_help

    def test_explicit_none_name_keeps_sub_app_name(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(name="admin")
        add_typer(app, sub_app, name=None)

        assert "admin" in get_commands(app)

    def test_explicit_settings_override_sub_app(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(help="Admin commands.", no_args_is_help=True)
        add_typer(app, sub_app, name="admin", help="Other help.", no_args_is_help=False)

        group = get_commands(app)["admin"]
        assert group.help == "Other help."
        assert not group.no_args_is_help

    def test_forwards_group_settings(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps()
        add_typer(
            app,
            sub_app,
            name="admin",
            aliases=("a",),
            epilog="The end.",
            deprecated=True,
            invoke_without_command=True,
            context_settings={"max_content_width": 120},
        )

        for group_name in ("admin", "a", "admin (a)"):
            group = get_commands(app)[group_name]
            assert isinstance(group, TyperGroup)
            assert group.epilog == "The end."
            assert group.deprecated
            assert group.invoke_without_command
            assert group.context_settings == {"max_content_width": 120}


class TestAliases:
    def test_registers_name_and_aliases_as_hidden(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin", aliases=("a", "adm"))

        commands = get_commands(app)
        assert commands["admin"].hidden
        assert commands["a"].hidden
        assert commands["adm"].hidden
        assert not commands["admin (a, adm)"].hidden

    @pytest.mark.parametrize("group_name", ["admin", "a"])
    def test_name_and_aliases_are_callable(self, invoke: Invoke, group_name: str) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin", aliases=("a",))

        result = invoke(app, group_name, "remove", "x")

        assert result.exit_code == 0, result.output
        assert result.output == "removing x\n"

    def test_uses_sub_app_name(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(name="admin")
        add_typer(app, sub_app, aliases=("a",))

        assert {"admin", "a", "admin (a)"} <= get_commands(app).keys()

    def test_help_shows_one_entry_with_aliases(self, invoke: Invoke) -> None:
        app, sub_app = make_apps(help="Admin commands.")
        add_typer(app, sub_app, name="admin", aliases=("a",))

        output = invoke(app, "--help").output

        assert "admin (a)" in output
        assert output.count("Admin commands.") == 1

    def test_requires_a_name(self) -> None:
        app, sub_app = make_apps()

        with pytest.raises(ValueError, match="name is required"):
            add_typer(app, sub_app, aliases=("a",))

    def test_hidden_hides_display_entry(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin", aliases=("a",), hidden=True)

        assert all(cmd.hidden for cmd in get_commands(app).values())


class TestAsciiName:
    @pytest.mark.parametrize("markup_mode", ["rich", "markdown", None])
    def test_help_page_shows_banner_and_body(self, invoke: Invoke, markup_mode: str | None) -> None:
        app, sub_app = make_apps(markup_mode)
        add_typer(app, sub_app, name="admin", ascii_name="Admin", help="Admin commands.")

        result = invoke(app, "admin", "--help")

        assert result.exit_code == 0, result.output
        output_lines = [line.strip(" │") for line in result.output.splitlines()]
        for art_line in render_ascii_art("Admin").splitlines():
            assert art_line.strip() in output_lines
        assert "Admin commands." in result.output
        assert "```" not in result.output

    @pytest.mark.parametrize("markup_mode", ["rich", "markdown", None])
    def test_commands_list_shows_plain_help(self, invoke: Invoke, markup_mode: str | None) -> None:
        app, sub_app = make_apps(markup_mode)
        add_typer(app, sub_app, name="admin", ascii_name="Admin", help="Admin commands.")

        output = invoke(app, "--help").output

        assert "Admin commands." in output
        assert first_banner_line("Admin") not in output

    def test_uses_sub_app_help_as_body(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(help="Admin commands.")
        add_typer(app, sub_app, name="admin", ascii_name="Admin")

        group = get_commands(app)["admin"]
        assert group.help is not None
        assert group.help.endswith("\n\nAdmin commands.")
        assert group.short_help == "Admin commands."

    def test_uses_callback_docstring_as_body(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps()

        def callback() -> None:
            """Admin commands."""

        add_typer(app, sub_app, name="admin", ascii_name="Admin", callback=callback)

        assert get_commands(app)["admin"].short_help == "Admin commands."

    def test_without_body_shows_blank_short_help(self, invoke: Invoke) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin", ascii_name="Admin")

        output = invoke(app, "--help").output

        assert "admin" in output
        assert first_banner_line("Admin") not in output

    def test_keeps_explicit_short_help(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps()
        add_typer(app, sub_app, name="admin", ascii_name="Admin", help="Admin.", short_help="Adm!")

        assert get_commands(app)["admin"].short_help == "Adm!"

    def test_applies_to_aliases(self, get_commands: GetCommands) -> None:
        app, sub_app = make_apps(None)
        add_typer(
            app, sub_app, name="admin", aliases=("a",), ascii_name="Admin", ascii_font="standard"
        )

        expected = "\b\n" + render_ascii_art("Admin", font="standard")
        for group_name in ("admin", "a", "admin (a)"):
            assert get_commands(app)[group_name].help == expected
