# Reference

- [API](api.md): every public name of `typer_swissknife`, with all parameters.
- [Undeclared option syntax](extra-options.md): exactly how `**kwargs` options are parsed.
- [Exceptions and errors](exceptions.md): what is raised at registration time and which
  usage errors a user can hit.

Everything is importable from the package root:

```python
import typer_swissknife

assert sorted(typer_swissknife.__all__) == [
    "DEFAULT_ASCII_FONT",
    "add_typer",
    "command",
    "get_ascii_help_text",
    "render_ascii_art",
]
```
