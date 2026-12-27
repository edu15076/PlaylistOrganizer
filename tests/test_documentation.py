import argparse
import ast
import json
import re
import sys
from pathlib import Path

import pytest

from playlist_organizer import __main__
from playlist_organizer.index import FolderIndex, GenreIndex
from playlist_organizer.organizer import Organizer


BASE_DIR = Path(__file__).parent.parent
README = BASE_DIR / "README.md"
GUIDE = BASE_DIR / "docs" / "creating-an-adapter.md"
DOCUMENTS = [README, *sorted((BASE_DIR / "docs").glob("*.md"))]
PACKAGES = ("file", "local", "playlist_organizer", "spotify", "tidal")


def modules() -> dict[str, ast.Module]:
    """Without the old code, that isn't in the repository"""
    paths = [
        path for package in PACKAGES for path in (BASE_DIR / package).rglob("*.py")
        if "outdated" not in path.parts
        and path != BASE_DIR / "playlist_organizer" / "spotify.py"]
    return {
        ".".join(path.relative_to(BASE_DIR).with_suffix("").parts):
            ast.parse(path.read_text(encoding="utf-8")) for path in paths}


def sections(text: str, level: int) -> dict[str, str]:
    """The text below each heading of this level that has a name of the code"""
    parts = re.split(rf"^#{{{level}}} `([\w.]+)`$", text, flags=re.M)
    return {
        name: re.split(rf"^#{{1,{level}}} ", content, flags=re.M)[0]
        for name, content in zip(parts[1::2], parts[2::2])}


def functions(node: ast.Module | ast.ClassDef) -> set[str]:
    return {child.name for child in node.body if isinstance(child, ast.FunctionDef)
            and not re.fullmatch(r"__\w+__", child.name)}


def documented_functions(text: str) -> set[str]:
    """The ones in the first column of the tables"""
    cells = re.findall(r"^\| (`.+?) \| ", text, flags=re.M)
    return {name for cell in cells for name in re.findall(r"`(\w+)\(", cell)}


def test_every_class_and_method_is_in_the_reference():
    documented = sections(
        (BASE_DIR / "docs" / "reference.md").read_text(encoding="utf-8"), level=2)
    missing, unknown = [], []
    for name, module in modules().items():
        classes = [node for node in module.body if isinstance(node, ast.ClassDef)]
        if not classes and not functions(module):
            continue
        section = documented.pop(name, "")
        class_sections = sections(section, level=3)
        own_text = section.split("\n### ")[0]
        missing += [f"{name}.{function}" for function in functions(module)
                    if f"`{function}(" not in own_text]
        unknown += [f"{name}.{function}" for function
                    in documented_functions(own_text) - functions(module)]
        for node in classes:
            if f"`{node.name}" not in section:
                missing.append(f"{name}.{node.name}")
            text = class_sections.pop(node.name, section)
            missing += [f"{node.name}.{method}" for method in functions(node)
                        if f"`{method}(" not in text and f"`{method}`" not in text]
            if text is not section:
                unknown += [f"{node.name}.{method}" for method
                            in documented_functions(text) - functions(node)]
        unknown += class_sections
    # These modules only have values
    unknown += documented.keys() - {
        "playlist_organizer.settings", "playlist_organizer.parser.item_parsers"}
    assert (missing, unknown) == ([], [])


def test_every_option_and_setting_is_in_the_readme(monkeypatch):
    readme = README.read_text(encoding="utf-8")
    options = []
    monkeypatch.setattr(
        argparse.ArgumentParser, "parse_args",
        lambda parser, argv: options.extend(parser._option_string_actions))
    __main__.parse_args([])
    settings = {
        name for path in BASE_DIR.glob("*/*.py") if path.parent.name in PACKAGES
        for name in re.findall(r'env(?:\.bool)?\(\s*"(\w+)"',
                               path.read_text(encoding="utf-8"))}

    assert "--apply" in options and "MUSIC_LIBRARY" in settings
    assert [option for option in options if option not in ("-h", "--help")
            and f"| `{option}`" not in readme] == []
    assert [name for name in settings if f"| `{name}` |" not in readme] == []


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda path: path.name)
def test_links(path):
    text = path.read_text(encoding="utf-8")
    broken = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith("http"):
            continue
        file, _, anchor = target.partition("#")
        linked = (path.parent / file).resolve() if file else path
        if not linked.exists() or anchor and anchor not in anchors(linked):
            broken.append(target)
    assert broken == []


def anchors(path: Path) -> set[str]:
    """As GitHub makes them"""
    text = re.sub(r"^```.*?^```", "", path.read_text(encoding="utf-8"),
                  flags=re.M | re.S)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
            for heading in re.findall(r"^#+ (.+)$", text, flags=re.M)}


def test_adapter_of_the_guide(local, tmp_path, monkeypatch):
    """The code of the guide is the one that runs here"""
    package = tmp_path / "json_service"
    package.mkdir()
    (package / "__init__.py").touch()
    files = re.findall(r"^`(json_service/\w+\.py)`\n\n```python\n(.*?)^```",
                       GUIDE.read_text(encoding="utf-8"), flags=re.M | re.S)
    for name, code in files:
        (tmp_path / name).write_text(code, encoding="utf-8")
    monkeypatch.syspath_prepend(tmp_path)

    music = tmp_path / "music.json"
    music.write_text(json.dumps({"playlists": {}, "tracks": {"t1": {
        "id": "t1", "title": "Flattening", "isrc": "US0000000001", "artist": "Death",
        "disc": 1, "number": 1,
        "album": {"title": "Human", "artist": "Death", "date": "1991"}}}}))
    try:
        from json_service.adapter import JsonAdapter

        def actions(dry_run: bool) -> list[tuple[str, int]]:
            return [(result.action, result.added) for result
                    in Organizer(local, JsonAdapter(music)).organize(
                        FolderIndex(), GenreIndex(), dry_run=dry_run,
                        only=lambda name: name.startswith("Death/"))]

        original = music.read_text()
        assert actions(dry_run=True) == [("create", 1)]
        assert music.read_text() == original
        assert actions(dry_run=False) == [("create", 1)]
        assert actions(dry_run=False) == [("override", 0)]

        source = JsonAdapter(music)
        assert [track.name for track in source.tracks()] == ["Flattening"]
        assert len(source.playlists(lambda name: True)) == 1
    finally:
        for name in [name for name in sys.modules if name.startswith("json_service")]:
            del sys.modules[name]
