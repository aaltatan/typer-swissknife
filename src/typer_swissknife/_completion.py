"""Make shell completion offer callable names instead of entries such as `list (ls, l)`."""

import typer
from typer._click.core import Context
from typer._click.shell_completion import CompletionItem
from typer.core import TyperGroup
from typer.models import DefaultPlaceholder

from ._helpers import split_display_name


class _AliasCompletionMixin(TyperGroup):
    """Complete the name of a command with aliases, or the alias being typed."""

    def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]:
        items = [
            item
            for item in super().shell_complete(ctx, incomplete)
            if len(split_display_name(item.value)) == 1
        ]

        for display_name in self.list_commands(ctx):
            names = split_display_name(display_name)
            cmd = self.get_command(ctx, display_name)

            if len(names) == 1 or cmd is None or cmd.hidden:
                continue

            match = next((name for name in names if name.startswith(incomplete)), None)

            if match is not None:
                items.append(CompletionItem(match, help=cmd.get_short_help_str()))

        return items


def enable_alias_completion(app: typer.Typer) -> None:
    """Extend the group class of `app` so completion understands aliases.

    shortcut: a `cls` passed later to `add_typer` or `@app.callback()` replaces this class;
    completion then offers the display names again. Wrap those classes too if that matters.
    """
    cls = app.info.cls

    if isinstance(cls, DefaultPlaceholder):
        cls = cls.value

    base = cls or TyperGroup

    if not issubclass(base, _AliasCompletionMixin):
        app.info.cls = type(base.__name__, (_AliasCompletionMixin, base), {})
