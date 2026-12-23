"""Internal helpers shared by `command` and `add_typer`."""

import inspect
from collections.abc import Iterable
from typing import Final

# Typer falls back to the full help text when `short_help` is empty, which
# would put the ASCII banner in the commands list. A single space renders as
# an empty description instead.
BLANK_SHORT_HELP: Final = " "


def normalize_aliases(aliases: Iterable[str] | None, *, name: str | None = None) -> tuple[str, ...]:
    """Return `aliases` as a tuple without duplicates and without `name`.

    A single string is treated as one alias, not as a sequence of characters.
    Any other iterable, including a generator, is read only once.

    Raises:
        ValueError: If an alias is empty or contains only whitespace.

    """
    if aliases is None:
        return ()

    if isinstance(aliases, str):
        aliases = (aliases,)

    unique: dict[str, None] = {}
    for alias in aliases:
        if not alias.strip():
            msg = "Aliases must not be empty"
            raise ValueError(msg)
        if alias != name:
            unique[alias] = None

    return tuple(unique)


def format_display_name(name: str, aliases: tuple[str, ...]) -> str:
    """Return the name shown in help output, such as `list (ls, l)`."""
    if not aliases:
        return name

    return f"{name} ({', '.join(aliases)})"


def split_display_name(display_name: str) -> tuple[str, ...]:
    """Return the name and aliases in a display name, the reverse of `format_display_name`."""
    name, _, aliases = display_name.partition(" (")

    return (name, *aliases.removesuffix(")").split(", ")) if aliases else (name,)


def first_paragraph(text: str | None) -> str | None:
    """Return the first paragraph of `text` on one line, or `None` if it is empty."""
    if not text:
        return None

    paragraph = inspect.cleandoc(text).split("\n\n", 1)[0]
    return " ".join(paragraph.split()) or None
