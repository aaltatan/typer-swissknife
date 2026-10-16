import pytest
from pyfiglet import FontNotFound, figlet_format
from typer_swissknife import DEFAULT_ASCII_FONT, get_ascii_help_text, render_ascii_art
from typer_swissknife import ascii as ascii_module


class TestRenderAsciiArt:
    def test_matches_figlet_output(self) -> None:
        expected = figlet_format("Hi", font=DEFAULT_ASCII_FONT)

        art = render_ascii_art("Hi")

        assert art == "\n".join(line.rstrip() for line in expected.splitlines()).strip("\n")

    def test_strips_trailing_whitespace_and_blank_edges(self) -> None:
        art = render_ascii_art("Hi", font="standard")

        assert not art.startswith("\n")
        assert not art.endswith("\n")
        assert all(line == line.rstrip() for line in art.splitlines())

    def test_uses_given_font(self) -> None:
        assert render_ascii_art("Hi", font="standard") != render_ascii_art("Hi")

    @pytest.mark.parametrize("text", ["", "   ", "\n"])
    def test_rejects_empty_text(self, text: str) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            render_ascii_art(text)

    def test_rejects_unknown_font(self) -> None:
        with pytest.raises(FontNotFound):
            render_ascii_art("Hi", font="no-such-font")


class TestGetAsciiHelpText:
    def test_markdown_mode_uses_code_fence(self) -> None:
        text = get_ascii_help_text("Hi", markup_mode="markdown")

        assert text == f"```text\n{render_ascii_art('Hi')}\n```"

    def test_rich_mode_uses_no_rewrap_marker(self) -> None:
        text = get_ascii_help_text("Hi", markup_mode="rich")

        assert text == "\b" + render_ascii_art("Hi")

    def test_rich_mode_escapes_markup(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ascii_module, "render_ascii_art", lambda *_, **__: "[bold]x[/bold]")

        text = get_ascii_help_text("Hi", markup_mode="rich")

        assert text == "\b\\[bold]x\\[/bold]"

    def test_plain_mode_uses_click_no_rewrap_paragraph(self) -> None:
        text = get_ascii_help_text("Hi", markup_mode=None)

        assert text == "\b\n" + render_ascii_art("Hi")

    def test_defaults_to_typer_markup_mode(self) -> None:
        assert get_ascii_help_text("Hi") == get_ascii_help_text("Hi", markup_mode="rich")

    @pytest.mark.parametrize("markup_mode", ["markdown", "rich", None])
    def test_appends_body_as_new_paragraph(self, markup_mode: str | None) -> None:
        banner = get_ascii_help_text("Hi", markup_mode=markup_mode)  # type: ignore[arg-type]

        text = get_ascii_help_text("Hi", body="Some help.", markup_mode=markup_mode)  # type: ignore[arg-type]

        assert text == banner + "\n\nSome help."

    @pytest.mark.parametrize("body", [None, ""])
    def test_skips_missing_body(self, body: str | None) -> None:
        assert get_ascii_help_text("Hi", body=body) == get_ascii_help_text("Hi")

    def test_uses_given_font(self) -> None:
        text = get_ascii_help_text("Hi", font="standard", markup_mode=None)

        assert text == "\b\n" + render_ascii_art("Hi", font="standard")
