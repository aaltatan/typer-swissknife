# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [0.4.0] - Unreleased

### Added

- `**kwargs` values are validated by Pydantic, like declared parameters. `Literal`, unions
  and `Annotated[int, Field(gt=0)]` work, and `datetime` accepts time zones.
- A list, set or tuple annotation on `**kwargs` collects every value of a repeated option.
- `**kwargs: Unpack[SomeTypedDict]` declares one typed option per key, listed in `--help`.
- An agent skill, `typer-swissknife`, is included in the package.

### Changed

- Typer 0.29.5 or newer is required, and Pydantic is a direct dependency.
- Error messages for invalid `**kwargs` values are now Pydantic's, such as
  `Input should be a valid integer`.
- Some `**kwargs` values are read differently: `int` accepts `5.0`, and `Decimal` rejects `NaN`.

### Fixed

- Shell completion offers `list` or the alias being typed instead of `list (ls, l)`, for
  commands and groups.
- An invalid `Decimal` in `**kwargs` is a usage error instead of a traceback.
- String annotations of `**kwargs`, as with `from __future__ import annotations`, work.

## [0.3.3] - 2026-12-08

### Changed

- The README shows the project banner at the top.

## [0.3.2] - 2026-12-08

### Changed

- The project is now licensed under the MIT License instead of the GNU GPL v3.

## [0.3.1] - 2026-12-01

### Fixed

- `command` and `add_typer` no longer pass `cls=None` when `cls` is not given, so apps
  with their own default command and group classes, such as django-typer's `Typer`,
  keep them. A `**kwargs` command extends the app's default command class.
- Commands of a class instance passed to `add_typer` are plain functions, so django-typer
  no longer passes its own command as `self`.

### Added

- "Django projects" guide: django-typer, typer-di and typer-swissknife together.

## [0.3.0] - 2026-12-01

### Added

- Classes as command groups: `add_typer(app, SomeClass)` or `add_typer(app, instance)`
  builds a sub-app from the methods decorated with `@command()` (without an app).
  Undecorated methods stay ordinary methods.
- A class passed to `add_typer` is instantiated on every command call, and its `__init__`
  parameters become options of every command, so typer-di `Depends` can inject shared
  objects such as a database session into `__init__`.
- The sub-app built from a class has the same type as the parent app, so `TyperDI` apps
  resolve `Depends` in methods and in `__init__`.
- Static methods, class methods and inherited commands are supported. The group name is
  the class name in kebab case, and its help is the class docstring.
- `add_typer` returns the sub-app, so groups can be nested.
- MkDocs documentation site, published to GitHub Pages.

### Changed

- `command()` accepts no app. It then only marks a method for `add_typer`. Using it like
  this on a function that is not a method raises `TypeError`.

## [0.2.0] - 2026-11-22

### Added

- `command()` collects undeclared options such as `--num1 10` into the function's
  `**kwargs`, converted with the `**kwargs` annotation.
- Undeclared options are accepted before, between or after positional arguments.
- Tests with typer-di.

### Fixed

- `**kwargs` values are converted without `typer._click.types`, which Typer 0.29 removed.
- Options that clash with a declared parameter, including typer-di dependencies, are
  rejected.
- mypy `--strict` and pyright errors.

## [0.1.1] - 2026-10-16

### Added

- `ascii_name` and `ascii_font` on `command()` draw a pyfiglet banner on the help page,
  formatted for the app's `rich_markup_mode`.
- `render_ascii_art` and `DEFAULT_ASCII_FONT` are exported.

### Fixed

- A group with aliases can be called by its own name.
- `add_typer` keeps the sub-app's own settings instead of overriding them with defaults.
- Aliases given as a generator or a single string are handled correctly; duplicates are
  dropped and empty aliases raise.
- Removed the broken `swissknife` console script.

## [0.1.0] - 2026-07-05

- First release: `command` and `add_typer` with aliases.

[0.3.1]: https://github.com/aaltatan/typer-swissknife/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/aaltatan/typer-swissknife/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/aaltatan/typer-swissknife/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/aaltatan/typer-swissknife/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/aaltatan/typer-swissknife/releases/tag/v0.1.0
