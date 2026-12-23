import pytest
import typer
from typer.core import TyperGroup
from typer.testing import CliRunner
from typer_swissknife import add_typer, command

from .conftest import Invoke


def complete(app: typer.Typer, words: str) -> list[str]:
    """Return what bash offers for `words`, where the last word is being typed."""
    result = CliRunner().invoke(
        app,
        [],
        prog_name="app",
        env={
            "_APP_COMPLETE": "complete_bash",
            "COMP_WORDS": f"app {words}",
            "COMP_CWORD": str(words.count(" ") + 1),
        },
    )

    return result.output.split()


def make_app(cls: type[TyperGroup] | None = None) -> typer.Typer:
    app = typer.Typer(cls=cls) if cls else typer.Typer()
    admin = typer.Typer()

    @command(app, name="list", aliases=("ls", "show"))
    def list_items() -> None: ...

    @command(app, name="secret", aliases=("sec",), hidden=True)
    def secret() -> None: ...

    @command(app)
    def remove() -> None: ...

    @command(admin, name="create", aliases=("new",))
    def create() -> None: ...

    @command(admin)
    def drop() -> None: ...

    add_typer(app, admin, name="users", aliases=("u",))

    return app


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        ("", {"list", "remove", "users"}),
        ("l", {"list"}),
        ("ls", {"ls"}),
        ("sh", {"show"}),
        ("r", {"remove"}),
        ("us", {"users"}),
        ("sec", set()),
        ("x", set()),
        ("users ", {"create", "drop"}),
        ("u n", {"new"}),
    ],
)
def test_completes_callable_names(words: str, expected: set[str]) -> None:
    assert set(complete(make_app(), words)) == expected


def test_still_completes_options() -> None:
    assert "--help" in complete(make_app(), "--")


def test_keeps_custom_group_class(invoke: Invoke) -> None:
    class LoudGroup(TyperGroup):
        def get_help(self, ctx: typer.Context) -> str:  # type: ignore[override]
            typer.echo("LOUD")

            return super().get_help(ctx)  # type: ignore[arg-type]

    app = make_app(LoudGroup)

    assert "LOUD" in invoke(app, "--help").output
    assert complete(app, "l") == ["list"]
