# Installation

typer-swissknife needs **Python 3.12 or newer**.

=== "uv"

    ```bash
    uv add typer-swissknife
    ```

=== "pip"

    ```bash
    pip install typer-swissknife
    ```

It depends on [Typer](https://pypi.org/project/typer/) (0.29.5 or newer),
[Pydantic](https://pypi.org/project/pydantic/) and
[pyfiglet](https://pypi.org/project/pyfiglet/), which draws the ASCII-art banners.

## Check it works

```python
from typer_swissknife import render_ascii_art

print(render_ascii_art("Hi"))
```

```text
██╗  ██╗██╗
██║  ██║██║
███████║██║
██╔══██║██║
██║  ██║██║
╚═╝  ╚═╝╚═╝
```

## Agent skill

The package includes a skill that teaches coding agents to use it, at
`typer_swissknife/.agents/skills/typer-swissknife/SKILL.md`. Copy that folder to where your
agent reads skills, such as `.claude/skills/`.

## Development

```bash
uv sync
uv run pytest
```

Tests run with branch coverage, and the run fails below 100%.
