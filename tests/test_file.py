import pytest

from file.adapter import FileAdapter
from file.document import FileError
from local.adapter import LocalAdapter
from playlist_organizer.__main__ import main
from playlist_organizer.index import FolderIndex, GenreIndex, PlaylistIndex
from playlist_organizer.organizer import Organizer
from tests.conftest import create_flac
from tests.test_adapters import files, service  # noqa: F401


INDEXES = FolderIndex(), GenreIndex()
ALL = *INDEXES, PlaylistIndex()

CONTENT = """\
# My library
version: 1
organization:
  folders:
    Rock/Genres: { index: genre, only: [Metal] }  # Only metal
    Rock/Albums: { index: folder }
playlists:
  - name: Favorites
    folder: Mine
    tracks: [US0000000002, US0000000001]
tracks:
  US0000000001:
    title: Flattening
    artist: Death
    album: Human
    date: 1991
    genres: [Technical Death Metal, Death Metal, Metal]
  US0000000002:
    title: Suicide Machine
    artist: Death
    album: Human
    date: 1991-10-22
    genres: [Pop]
"""


def write(path, content=CONTENT):
    path.write_text(content, encoding="utf-8")
    return FileAdapter(path)


def transfer(source, target, *indexes, dry_run=False, **kwargs):
    return {result.name: result for result in Organizer(source, target).organize(
        *indexes, dry_run=dry_run, **kwargs)}


def set_whole(path):
    path.write_text(path.read_text("utf-8").replace(
        "partial: true", "partial: false"), "utf-8")


def test_library_round_trip(local, library, service, tmp_path):
    """Through the file gives the same as directly, without the tree of MusicBee"""
    create_flac(library / "Pop" / "1.flac", title="Song", artist="AC/DC",
                albumartist="AC/DC", album="Pop", genre=["Pop"])
    adapter, state = service
    state.catalog["4"] = ("Song", "US0000000004", "AC/DC", "Pop", 1, 1)
    transfer(local, adapter, *INDEXES)
    expected = {p["name"]: p["description"] for p in state.playlists.values()}
    tracks = state.names()
    state.playlists.clear()

    path = tmp_path / "library.yaml"
    transfer(local, FileAdapter(path), *INDEXES)
    assert str(library) not in path.read_text("utf-8")
    set_whole(path)
    transfer(FileAdapter(path), adapter, *ALL)
    assert state.names() == tracks
    assert {p["name"] for p in state.playlists.values()} == expected.keys()


def test_playlists_as_they_are(tidal, tidal_session, spotify, spotify_client, tmp_path):
    tidal_session.add_playlist("Mine/B", "my own list", ["3", "1", "2"])
    tidal_session.add_playlist("Rock", "", ["2"])
    tidal_session.add_playlist("Rock", "process=True tags=Rock", ["1", "gone"])
    spotify_client.catalog = {
        f"s{id}": track for id, track in spotify_client.catalog.items()}
    path = tmp_path / "playlists.yaml"

    results = transfer(tidal, FileAdapter(path), PlaylistIndex())
    assert results["Rock (2)"].notes == ["1 items aren't available in tidal"]
    transfer(FileAdapter(path), spotify, *ALL)
    assert spotify_client.names() == {
        "Mine/B": ["s3", "s1", "s2"], "Rock": ["s2"], "Rock (2)": ["s1"]}

    # And back, the original ones aren't touched
    before = tidal_session.names()
    transfer(FileAdapter(path), tidal, PlaylistIndex(), only=lambda n: n == "Mine/B")
    assert tidal_session.names() == before


def test_only_reads_the_chosen_playlists(tidal, tidal_session, tmp_path):
    tidal_session.add_playlist("A", "", ["1"])
    other = tidal_session.add_playlist("B", "", ["2"])
    results = transfer(tidal, FileAdapter(tmp_path / "f.yaml"), PlaylistIndex(),
                       only=lambda name: name == "A")
    assert list(results) == ["A"]
    assert not [call for call in tidal_session.calls if other in call[1]]


def test_folders(
        local, tidal, tidal_session, spotify, spotify_client, genres, tmp_path):
    write(tmp_path / "f.yaml")
    file = FileAdapter(tmp_path / "f.yaml", genres)
    transfer(file, tidal, *ALL)
    assert set(tidal_session.names()) == {
        "Death", "Death/(1991) Human", "Metal", "Metal/Death Metal",
        "Metal/Technical Death Metal", "Favorites"}
    transfer(file, spotify, *ALL)
    assert set(spotify_client.names()) == {
        "Rock/Albums/Death", "Rock/Albums/Death/(1991) Human", "Rock/Genres/Metal",
        "Rock/Genres/Metal/Death Metal", "Rock/Genres/Metal/Technical Death Metal",
        "Mine/Favorites"}
    assert spotify_client.names()["Mine/Favorites"] == ["2", "1"]
    transfer(file, local, *ALL)
    output = files(tmp_path / "output")
    assert "Rock/Albums/Death/(1991) Human/1. Flattening.flac" in output
    assert "Mine/Favorites/Death/(1991) Human/1. Flattening.flac" in output
    assert not any(name.startswith(("Artists", "Genres")) for name in output)


def test_names_and_genres_of_the_file(service, tmp_path):
    adapter, state = service
    transfer(write(tmp_path / "f.yaml", CONTENT.replace("  folders:", """\
  indexes: [folder, genre]
  names:
    album: "{artist} - {album} [{year}]"
    subgenre: "{genre} > {subgenre}"
  genres:
    Heavy: { Pop: , Metal: { Death Metal: , Technical Death Metal: } }
  folders:""").replace("only: [Metal]", "only: [Nothing]").replace(
        "Rock/Albums: { index: folder }", "Other: { index: folder, only: [Nothing] }")),
        adapter, *INDEXES)
    assert set(state.names()) == {
        "Death", "Death - Human [1991]", "Heavy", "Heavy > Pop", "Heavy > Metal",
        "Heavy > Death Metal", "Heavy > Technical Death Metal"}


def test_file_that_exists_keeps_what_the_user_wrote(local, tmp_path):
    file = write(tmp_path / "f.yaml", CONTENT.replace("title: Flattening", "title: Mine"))
    results = transfer(local, file, *INDEXES)
    text = (tmp_path / "f.yaml").read_text("utf-8")
    assert "# My library" in text and "# Only metal" in text
    assert "title: Mine" in text and "genres: [Pop]" in text
    assert text.count("Suicide Machine") == 1  # Even with no ISRC in the library
    assert "US0000000003" in text
    assert "indexes" not in text  # The folders already have both
    assert results["Wage"].added == 1

    again = transfer(local, FileAdapter(tmp_path / "f.yaml"), *INDEXES)
    assert (tmp_path / "f.yaml").read_text("utf-8") == text
    assert not any(result.added for result in again.values())


def test_corrected_id_and_missing_tracks(tidal, tidal_session, tmp_path):
    path = tmp_path / "f.yaml"
    file = write(path)
    del tidal_session.catalog["2"]
    transfer(file, tidal, PlaylistIndex())
    data = FileAdapter(path).document
    assert data.tracks["US0000000001"]["ids"] == {"tidal": "1"}
    assert data.data["missing"] == {"tidal": ["US0000000002"]}

    path.write_text(path.read_text("utf-8").replace("tidal: '1'", "tidal: '3'").replace(
        "genres: [Pop]", "genres: [Pop]\n    ids: {tidal: 77}"), "utf-8")
    transfer(FileAdapter(path), tidal, PlaylistIndex())
    assert tidal_session.names()["Favorites"] == ["77", "3"]
    assert "missing" not in FileAdapter(path).document.data


def test_dry_run_changes_nothing(local, tidal, tidal_session, tmp_path):
    assert transfer(local, FileAdapter(tmp_path / "new.yaml"), *INDEXES, dry_run=True)
    assert not (tmp_path / "new.yaml").exists()
    assert transfer(write(tmp_path / "f.yaml"), tidal, *ALL, dry_run=True)
    assert not tidal_session.playlists
    assert (tmp_path / "f.yaml").read_text("utf-8") == CONTENT


def test_partial_file_only_adds(service, tmp_path):
    adapter, state = service
    generated = "action=override process=True type=playlist tags=Metal"
    state.add_playlist("Death", generated, ["3"])
    path = tmp_path / "f.yaml"
    content = CONTENT.replace(
        "Rock/Albums: { index: folder }", "").replace("folders:", "indexes: [folder]\n  folders:")
    transfer(write(path, content), adapter, *INDEXES)
    assert state.names()["Death"] == ["3", "1", "2"]
    transfer(write(path, "partial: false\n" + content), adapter, *INDEXES)
    assert state.names()["Death"] == ["1", "2"]


def test_same_recording_in_two_albums(local, library, tmp_path):
    create_flac(library / "Best" / "1.flac", title="Flattening", artist="Death",
                albumartist="Death", album="Best", isrc="US0000000001", genre=["Rock"])
    transfer(local, FileAdapter(tmp_path / "f.yaml"), *INDEXES)
    tracks = FileAdapter(tmp_path / "f.yaml").document.tracks
    albums = {key: track["album"] for key, track in tracks.items()
              if key.startswith("US0000000001")}
    assert sorted(albums.values()) == ["Best", "Human"]


def test_genres_that_need_the_path(tidal, tidal_session, tmp_path):
    tidal_session.add_playlist("a", "process=True tags=Metal{Doom}", ["1"])
    tidal_session.add_playlist("b", "process=True tags=Metal,Rock{Doom}", ["2"])
    transfer(tidal, FileAdapter(tmp_path / "f.yaml"), GenreIndex())
    tracks = {track.name: set(track.metadata.item__tags.data.paths())
              for track in FileAdapter(tmp_path / "f.yaml").tracks()}
    assert tracks == {
        "Flattening": {("Metal",), ("Metal", "Doom")},
        "Suicide Machine": {("Metal",), ("Rock",), ("Rock", "Doom")}}


@pytest.mark.parametrize("old, new, line, message", [
    ("version: 1", "version: 2", 2, "must be 1"),
    ("index: genre", "index: other", 5, "folder or genre"),
    ("folders:", "folder:", 4, "unknown key 'folder'"),
    ("US0000000002, US0000000001]", "US0000000009]", 10, "US0000000009"),
    ("title: Suicide Machine", "title: 1.10", 19, "in quotes"),
    ("    album: Human\n    date: 1991-10-22\n", "", 18, "'album' is missing"),
    ("genres: [Pop]", "genres: Pop", 23, "must be a list"),
    ("date: 1991-10-22", "date: last year", 22, "1991"),
    ("genres: [Pop]", "ids: [1]", 23, "name: value"),
    ("  folders:", "  names: { album: '{title}' }\n  folders:", 4, "title"),
    ("genres: [Pop]", "genres: [Pop", 24, ""),
    ("  US0000000002:\n", "  US0000000001:\n", 18, "duplicate"),
])
def test_errors_have_the_line(tmp_path, old, new, line, message):
    path = tmp_path / "f.yaml"
    with pytest.raises(FileError) as error:
        write(path, CONTENT.replace(old, new)).tracks()
    assert any(text.startswith(f"{path}:{line}: ") and message in text
               for text in str(error.value).splitlines()), str(error.value)


def test_command_line(library, genres, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("playlist_organizer.__main__.MUSICBEE_GENRES", genres)
    path = tmp_path / "f.yaml"
    main(["--target", "file", "--file", str(path), "--library", str(library),
          "--apply"])
    assert "9 groups" in capsys.readouterr().out
    main(["--source", "file", "--target", "local", "--file", str(path),
          "--library", str(library), "--output", str(tmp_path / "out")])
    assert "nothing was written" in capsys.readouterr().out
    path.write_text("version: 3\ntracks:", "utf-8")
    with pytest.raises(SystemExit, match="f.yaml:1: 'version' must be 1"):
        main(["--source", "file", "--target", "local", "--file", str(path),
              "--library", str(library), "--output", str(tmp_path / "out")])
