from functools import cached_property

from playlist_organizer.adapter import Adapter
from tidal.client import TidalClient, create_client
from tidal.reader import TidalReader
from tidal.writer import TidalWriter


class TidalAdapter(Adapter):
    name = "tidal"

    @cached_property
    def _client(self) -> TidalClient:
        return create_client()

    def _create_reader(self) -> TidalReader:
        return TidalReader(self.name, self._client)

    def _create_writer(self) -> TidalWriter:
        return TidalWriter(self.name, self._client, self.reader)

    def loose_playlists(self) -> set[str]:
        return {playlist["id"] for playlist in self._client.loose_playlists()}
