# Undeclared options (`**kwargs`)

Typer only accepts the options you declare. With `command`, a function that takes
`**kwargs` also receives any `--key value` option you did **not** declare.

```python
import typer

from typer_swissknife import command

app = typer.Typer()


@command(app)
def some_command(name: str, **options: int) -> None:
    print(name, options)


@command(app)
def other() -> None: ...
```

```console
$ python app.py some-command Abdullah --num1 10 --num2 20
Abdullah {'num1': 10, 'num2': 20}

$ python app.py some-command Abdullah --num1=10 --page-size=50
Abdullah {'num1': 10, 'page_size': 50}

$ python app.py some-command --num1 10 Abdullah
Abdullah {'num1': 10}

$ python app.py some-command Abdullah --num1 abc
Usage: app.py some-command [OPTIONS] NAME
Try 'app.py some-command --help' for help.
┌─ Error ─────────────────────────────────────────────────────────────────────────────────────────┐
│ Invalid value for --num1: Input should be a valid integer, unable to parse string as an integer │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## The rules

- Both `--key value` and `--key=value` work, and can be mixed.
- Undeclared options can go before, between or after the arguments.
- Dashes in the name become underscores: `--page-size` gives `page_size`.
- A repeated option keeps its last value, unless the annotation is a list, set or tuple.
- Only long options (`--key`) are collected. `-x` is an error.

The full syntax, including every error, is in
[Undeclared option syntax](../reference/extra-options.md).

## Value types

Each value is validated by [Pydantic](https://docs.pydantic.dev/) with the annotation of
`**kwargs`, as Typer does for declared parameters:

| Annotation | `--x 5` gives | Notes |
| --- | --- | --- |
| none, `str` or `Any` | `"5"` | values stay strings |
| `int` | `5` | negative numbers work: `--dx -5` |
| `float` | `5.0` | |
| `bool` | | `1 true t yes y on` / `0 false f no n off`, any case |
| an `Enum` | `Color("5")` | converted by **value** |
| `Path`, `Decimal`, `datetime`, `UUID`, ... | `Path("5")` | any type Pydantic supports |
| `Literal["5", "6"]`, `int \| None` | `"5"`, `5` | |
| `Annotated[int, Field(gt=0)]` | `5` | constraints are checked |
| `list[int]` (also `set`, `tuple[int, ...]`) | `[5]` | `--x 5 --x 6` gives `[5, 6]` |
| your own function, dataclass or class | `annotation("5")` | called with the string |

A value Pydantic rejects exits with a usage error such as
`Invalid value for --num1: Input should be greater than 0`.

!!! warning "Your own functions and classes"
    They are called directly, and only `ValueError` and `TypeError` become usage errors.
    Any other exception surfaces as a traceback.

```python
from pathlib import Path


@command(app)
def export(**paths: Path) -> None:
    for name, path in paths.items():
        print(name, path.suffix)
```

```console
$ python app.py export --out report.txt --log run.log
out .txt
log .log
```

## Typed options with `Unpack[TypedDict]`

When you know the option names, describe them with a `TypedDict`. Every key gets its own type
and becomes a declared Typer option:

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

```console
$ python app.py search bikes -o me --page-size 5
bikes {'owner': 'me', 'page_size': 5}

$ python app.py search bikes
bikes {}
```

- The options are listed in `--help`, and unknown options are rejected.
- A key that is not required (`total=False` or `NotRequired`) is left out of `**kwargs` when
  the option is not given. A required key is a required option.
- A key with the name of another parameter raises `ValueError` when the command is registered.

The rest of this page is about undeclared options, without a `TypedDict`.

## Mixing with declared parameters

Declared arguments and options work as usual, alongside the undeclared ones:

```python
@command(app)
def deploy(
    env: str,
    replicas: int = typer.Option(1, "--replicas", "-r"),
    force: bool = typer.Option(False, "--force/--no-force"),
    **labels: str,
) -> None:
    print(env, replicas, force, labels)
```

```console
$ python app.py deploy --team core -r 3 --force prod
prod 3 True {'team': 'core'}
```

An undeclared option with the same name as a declared parameter is an error
(`Option --env clashes with a declared parameter`), so `**kwargs` never silently
overrides an argument.

## What else to know

- Undeclared options are **not listed** in `--help`; document them in the help text.
- Other commands of the same app are not affected: they still reject unknown options.
- Aliases and `ascii_name` work together with `**kwargs`.
- Your own `context_settings` win. Passing `context_settings={"ignore_unknown_options": False}`
  turns the feature back off for that command.
- `no_args_is_help=True` does not trigger when only undeclared options are given.
- A custom `cls` is kept; `command` subclasses it to reorder the arguments.
- The function is returned unchanged, so you can still call it with keyword arguments:
  `export(out=Path("a.txt"))`.

## With typer-di

Apps built with [typer-di](https://pypi.org/project/typer-di/)'s `TyperDI` work too.
Options declared by `Depends(...)` dependencies are resolved by typer-di, listed in
`--help`, and not collected into `**kwargs`.

```python
from typing import Annotated

import typer
from typer_di import Depends, TyperDI

from typer_swissknife import command

app = TyperDI()


def get_user(user: str = typer.Option("guest", "--user", "-u")) -> str:
    return user.upper()


@command(app, aliases=("g",))
def greet(name: str, user: Annotated[str, Depends(get_user)], **numbers: int) -> None:
    print(name, user, numbers)


@command(app)
def other() -> None: ...
```

```console
$ python app.py g Abdullah -u bob --num1 10
Abdullah BOB {'num1': 10}
```
