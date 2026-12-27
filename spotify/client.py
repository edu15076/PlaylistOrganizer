import spotipy
from spotipy.cache_handler import CacheFileHandler
from spotipy.oauth2 import SpotifyOAuth, SpotifyOauthError

from playlist_organizer.settings import BASE_DIR, env


SCOPE = (
    "playlist-read-private "
    "playlist-read-collaborative "
    "playlist-modify-private "
    "playlist-modify-public "
    "user-library-read"
)


CACHE_PATH = BASE_DIR / ".cache"


def create_client() -> spotipy.Spotify:
    auth = SpotifyOAuth(
        client_id=env("SPOTIFY_CLIENT_ID"),
        client_secret=env("SPOTIFY_CLIENT_SECRET"),
        redirect_uri=env("SPOTIFY_REDIRECT_URI"),
        scope=SCOPE,
        cache_handler=CacheFileHandler(cache_path=str(CACHE_PATH)),
    )
    try:
        auth.validate_token(auth.cache_handler.get_cached_token())
    except SpotifyOauthError:
        # The saved login has expired, so it asks for a new one
        CACHE_PATH.unlink()
    return spotipy.Spotify(auth_manager=auth)
