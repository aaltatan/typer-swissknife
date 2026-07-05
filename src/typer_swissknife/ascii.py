from pyfiglet import figlet_format


def get_ascii_help_text(title: str, *, body: str | None = None) -> str:
    text = "```text\n" + figlet_format(title, font="ansi_shadow") + "```"

    if body is not None:
        text += "\n" + body

    return text
