import pytest
from typer_swissknife._helpers import first_paragraph, format_display_name, normalize_aliases


class TestNormalizeAliases:
    def test_none_gives_empty_tuple(self) -> None:
        assert normalize_aliases(None) == ()

    def test_single_string_is_one_alias(self) -> None:
        assert normalize_aliases("ls") == ("ls",)

    def test_reads_generator_once(self) -> None:
        assert normalize_aliases(alias for alias in ("ls", "l")) == ("ls", "l")

    def test_removes_duplicates_keeping_order(self) -> None:
        assert normalize_aliases(["l", "ls", "l"]) == ("l", "ls")

    def test_removes_primary_name(self) -> None:
        assert normalize_aliases(["list", "ls"], name="list") == ("ls",)

    @pytest.mark.parametrize("alias", ["", "  "])
    def test_rejects_empty_alias(self, alias: str) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            normalize_aliases(["ls", alias])


class TestFormatDisplayName:
    def test_without_aliases(self) -> None:
        assert format_display_name("list", ()) == "list"

    def test_with_aliases(self) -> None:
        assert format_display_name("list", ("ls", "l")) == "list (ls, l)"


class TestFirstParagraph:
    @pytest.mark.parametrize("text", [None, "", "   \n  "])
    def test_empty_gives_none(self, text: str | None) -> None:
        assert first_paragraph(text) is None

    def test_joins_lines_of_first_paragraph(self) -> None:
        text = """
            List all
            the users.

            More details here.
        """

        assert first_paragraph(text) == "List all the users."
