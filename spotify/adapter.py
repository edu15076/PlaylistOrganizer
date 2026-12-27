from functools import cached_property

import spotipy

from playlist_organizer.adapter import Adapter
from spotify.client import create_client
from spotify.reader import SpotifyReader
from spotify.writer import SpotifyWriter


class SpotifyAdapter(Adapter):
    name = "spotify"

    @cached_property
    def _client(self) -> spotipy.Spotify:
        return create_client()

    def _create_reader(self) -> SpotifyReader:
        return SpotifyReader(self.name, self._client)

    def _create_writer(self) -> SpotifyWriter:
        return SpotifyWriter(self.name, self._client, self.reader)
