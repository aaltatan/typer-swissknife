"""Render ASCII-art banners for Typer help text."""

from typing import Final

from pyfiglet import figlet_format
from rich.markup import escape
from typer.core import DEFAULT_MARKUP_MODE, MarkupMode

DEFAULT_ASCII_FONT: Final = "ansi_shadow"


def render_ascii_art(text: str, *, font: str = DEFAULT_ASCII_FONT) -> str:
    """Render `text` as ASCII art with the given pyfiglet `font`.

    Trailing whitespace is removed from every line, and blank lines are
    removed from the start and end of the result.

    Raises:
        ValueError: If `text` is empty or contains only whitespace.
        pyfiglet.FontNotFound: If `font` is not a known pyfiglet font.

    """
    if not text.strip():
        msg = "ASCII art text must not be empty"
        raise ValueError(msg)

    lines = (line.rstrip() for line in figlet_format(text, font=font).splitlines())
    return "\n".join(lines).strip("\n")


def get_ascii_help_text(
    title: str,
    *,
    body: str | None = None,
    font: str = DEFAULT_ASCII_FONT,
    markup_mode: MarkupMode = DEFAULT_MARKUP_MODE,
) -> str:
    r"""Build help text that starts with `title` drawn as an ASCII-art banner.

    Typer handles line breaks differently in each markup mode. To keep the
    banner intact, it is wrapped in the right way for `markup_mode`:

    - `"markdown"`: a fenced `text` code block.
    - `"rich"`: a paragraph prefixed with `\b`, with Rich markup escaped.
    - `None` (plain Click): a `\b` paragraph, which Click does not rewrap.

    Args:
        title: The text drawn as the banner.
        body: Optional help text shown below the banner as its own paragraph.
        font: The pyfiglet font used for the banner.
        markup_mode: The `rich_markup_mode` of the Typer app that will show
            this help text.

    Example:
    ```python
    import typer

    from typer_swissknife import get_ascii_help_text

    app = typer.Typer()


    @app.command(help=get_ascii_help_text("Users", body="Manage users."))
    def users() -> None: ...
    ```

    """
    art = render_ascii_art(title, font=font)

    if markup_mode == "markdown":
        text = f"```text\n{art}\n```"
    elif markup_mode == "rich":
        text = "\b" + escape(art)
    else:
        text = "\b\n" + art

    if body:
        text += "\n\n" + body

    return text
