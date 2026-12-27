import pytest

from file.adapter import FileAdapter
from playlist_organizer.index import FolderIndex, GenreIndex, PlaylistIndex
from playlist_organizer.organizer import Organizer
from tidal.albums import SavedAlbums, downloaded
from tidal.folders import file_folders, folder_of, pending_moves


CLASSIFICATION = """\
version: 1
organization:
  folders:
    Rock/Genres: { index: genre, only: [Rock, Metal] }
    Rock/Albums: { index: folder, only: [Rock, Metal] }
    Classical: { index: genre, only: [Classical] }
  playlists:
    - name: Favorites
      folder: Rock
      tracks: [US0000000002, US0000000001]
tracks:
  US0000000001:
    title: Flattening
    artist: Death
    album: Human
    genres: [Technical Death Metal, Death Metal, Metal]
  US0000000002:
    title: Suicide Machine
    artist: Death
    album: Human
    genres: [Technical Death Metal, Death Metal, Metal]
"""
INDEXES = FolderIndex(), GenreIndex(), PlaylistIndex()


@pytest.fixture
def file(tmp_path, genres):
    path = tmp_path / "new.yaml"
    path.write_text(CLASSIFICATION, encoding="utf-8")
    return FileAdapter(path, genres)


def save_new_albums(tidal) -> list[str]:
    saved = SavedAlbums(tidal._client, list(tidal.reader.containers()))
    albums = saved.new()
    for album in albums:
        saved.create_playlist(album)
    return [album.name for album in albums]


def test_new_albums(tidal, tidal_session):
    tidal_session.saved_albums = ["Human", "Core"]
    # Made by hand, only with the title
    tidal_session.add_playlist("core (Deluxe)", "", ["3"])
    tidal_session.add_playlist("Human", "", ["3"])  # From another artist
    tidal_session.add_playlist("Human", "action=override process=True tags=Human")
    assert save_new_albums(tidal) == ["Death/(1991) Human"]
    assert tidal_session.names()["Death/(1991) Human"] == ["1", "2"]
    assert save_new_albums(tidal) == []


def test_owned_album_is_not_new(tidal, tidal_session, local):
    tidal_session.saved_albums = ["Human", "Core"]
    tidal_session.catalog["3"] = (
        "Other", "US0000000009", "Wage", "Core", 1, 1)  # Not the one in the library
    saved = SavedAlbums(tidal._client, [], local.tracks())
    assert [album.title for album in saved.new()] == ["Core"]


def test_album_from_listening_to_classified(
        tidal, tidal_session, file, local, monkeypatch):
    tidal_session.saved_albums = ["Human"]
    save_new_albums(tidal)
    [album] = tidal.reader.containers()
    assert folder_of(album) == "Listen Later"
    assert downloaded([album], local) == [album]

    list(Organizer(file, tidal).organize(*INDEXES, dry_run=False))
    # The file has no year, but it is the same playlist
    assert tidal_session.names() == {
        "Death/(1991) Human": ["1", "2"],
        "Death": ["1", "2"],
        "Metal": ["1", "2"],
        "Metal/Death Metal": ["1", "2"],
        "Metal/Technical Death Metal": ["1", "2"],
        "Favorites": ["2", "1"],
    }
    assert "Technical Death Metal" in tidal_session.playlists[album.id]["description"]

    # The album is in the Queue, so it isn't loose
    monkeypatch.setattr(
        tidal, "loose_playlists", lambda: tidal_session.playlists.keys() - {album.id})
    moves = pending_moves(tidal, file_folders(file, tidal))
    assert {folder: {p.name for p in moves[folder]} for folder in moves} == {
        "Rock/Albums": {"Death", "Death/(1991) Human"},
        "Rock/Genres": {
            "Metal", "Metal/Death Metal", "Metal/Technical Death Metal"},
        "Rock": {"Favorites"},
    }
