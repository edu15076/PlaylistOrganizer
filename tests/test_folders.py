import pytest

from tidal.folders import folder_of, pending_moves


@pytest.mark.parametrize("name, description, folder", [
    ("Metal/Deathcore", "tags=Metal{Deathcore}", "Rock/Genres"),
    ("Rock/Grunge (Pure)", "tags=Rock{Grunge}", "Rock/Genres"),
    ("Classical/Nocturne", "tags=Classical{Nocturne}", "Classical"),
    ("Electronic", "tags=Electronic,Rock", "Electronic"),
    ("Portishead", "tags=Electronic{Trip-hop}", "Electronic"),
    ("Swans/(1996) Album", "tags=Other{Drone},Rock", "Rock/Albums"),
    ("Mine", "", None),
])
def test_folder_of(tidal, tidal_session, name, description, folder):
    tidal_session.add_playlist(name, f"process=True {description}")
    assert folder_of(tidal.reader.containers()[0]) == folder


def test_pending_moves(tidal, tidal_session, monkeypatch):
    loose = tidal_session.add_playlist("Metal/Doom", "process=True tags=Metal{Doom}")
    tidal_session.add_playlist("Metal/Black", "process=True tags=Metal{Black}")
    mine = tidal_session.add_playlist("Mine", "")
    monkeypatch.setattr(tidal, "loose_playlists", lambda: {loose, mine})
    moves = pending_moves(tidal)
    assert {folder: [p.id for p in moves[folder]] for folder in moves} == {
        "Rock/Genres": [loose]}
