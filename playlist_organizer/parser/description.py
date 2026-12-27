import html


def parse_description(description: str | None) -> dict[str, str]:
    """
    Reads the `key=value other="value with spaces"` form from a container description,
    text that is not in this form is ignored
    """
    description = html.unescape(description or "")  # Spotify returns it escaped
    parts = []
    open_str = False
    last_split = 0

    for i, char in enumerate(description):
        if char == '"':
            open_str = not open_str
        elif char == ' ' and not open_str:
            parts.append(description[last_split:i])
            last_split = i + 1

    parts.append(description[last_split:])

    return {
        key: value.removesuffix('"').removeprefix('"')
        for key, separator, value in (part.partition('=') for part in parts)
        if separator
    }
