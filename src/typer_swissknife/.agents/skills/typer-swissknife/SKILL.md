---
name: typer-swissknife
description: How to use typer-swissknife with Typer. Use when a project depends on typer-swissknife, or when a Typer CLI needs command aliases, commands grouped in a class, ASCII-art help banners, or options collected into **kwargs.
---

# typer-swissknife

`command(app, ...)` replaces `@app.command(...)` and `add_typer(app, sub_app, ...)` replaces
`app.add_typer(sub_app, ...)`. Both take the same keyword arguments as Typer, plus the ones
below. Plain Typer commands can stay in the same app; use these only where they add something.

## Aliases

```python
import typer

from typer_swissknife import add_typer, command

app = typer.Typer()
users = typer.Typer(help="Manage users.")


@command(users, name="list", aliases=("ls", "l"))
def list_users() -> None:
    """List all users."""


add_typer(app, users, name="users", aliases=("u",))
```

- Do not register the function again for each alias. Help shows one entry, `list (ls, l)`.
- `add_typer` needs a name for aliases: pass `name`, or set it on the sub-app.

## Commands in a class

Decorate methods with `@command()`, with parentheses and **without** an app, then pass the
class to `add_typer`.

```python
class Reports:
    """Build reports."""

    def __init__(self, database: str = "main.db") -> None:
        self.database = database

    @command(aliases=("d",))
    def daily(self, day: str) -> None:
        """Build the daily report."""


add_typer(app, Reports)
```

- A class is instantiated on every call, and its `__init__` parameters become options or
  arguments of every command. Pass an instance instead to share one object.
- The group is named after the class in kebab case, and the class docstring is its help.
- Methods without `@command()` are not commands.

## Options collected into `**kwargs`

Known names, each with its own type: use `Unpack[TypedDict]`. These are real options, so they
appear in `--help`, and unknown options are rejected.

```python
from typing import Annotated, TypedDict, Unpack

from pydantic import Field


class Filters(TypedDict, total=False):
    owner: Annotated[str, typer.Option("--owner", "-o", help="Owner name.")]
    page_size: Annotated[int, Field(gt=0)]


@command(app)
def search(text: str, **filters: Unpack[Filters]) -> None:
    print(text, filters)
```

- A key that is not required is missing from `filters` when the option is not given, so read
  it with `filters.get("owner")`.

Any name, one type: annotate `**kwargs` with that type. `--page-size 5` becomes `page_size`.

```python
@command(app)
def deploy(env: str, **labels: str) -> None:
    print(env, labels)
```

- Values are validated by Pydantic, so `Annotated[int, Field(gt=0)]`, `Literal` and
  `int | None` work.
- `list[int]` collects a repeated option. Other types keep the last value.
- These options are not listed in `--help`; mention them in the docstring.

Prefer ordinary declared parameters when the function does not need a dictionary.

## ASCII-art banner

`ascii_name="Users"` on `command` or `add_typer` draws a banner on that help page only.
`ascii_font` takes any pyfiglet font. For `typer.Typer(help=...)`, use
`get_ascii_help_text("My App", body="...")`.
