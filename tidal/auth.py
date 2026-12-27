import base64
import hashlib
import json
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import requests


AUTHORIZE_URL = "https://login.tidal.com/authorize"
TOKEN_URL = "https://auth.tidal.com/v1/oauth2/token"
SCOPE = (
    "playlists.read "
    "playlists.write "
    "collection.read "
    "collection.write "
    "search.read "
    "user.read"
)


class TidalAuth:
    """Authorization code flow with PKCE, the login is made in the browser"""

    def __init__(self, client_id: str, redirect_uri: str, token_path: Path):
        self._client_id = client_id
        self._redirect_uri = redirect_uri
        self._token_path = token_path
        self._token = self._load_token()

    def access_token(self) -> str:
        if not self._token:
            self._login()
        elif self._token["expires_at"] < time.time() + 60:
            self.refresh()
        return self._token["access_token"]

    def refresh(self) -> None:
        try:
            self._request_token(
                grant_type="refresh_token",
                refresh_token=self._token["refresh_token"],
            )
        except requests.HTTPError:
            self._login()

    def _load_token(self) -> dict | None:
        if not self._token_path.exists():
            return None
        return json.loads(self._token_path.read_text(encoding="utf-8"))

    def _request_token(self, **data) -> None:
        response = requests.post(
            TOKEN_URL, data=data | {"client_id": self._client_id}, timeout=30)
        response.raise_for_status()
        token = response.json()
        self._token = {
            "access_token": token["access_token"],
            # It is only sent again when it changes
            "refresh_token": token.get("refresh_token") or data.get("refresh_token"),
            "expires_at": time.time() + token["expires_in"],
        }
        self._token_path.write_text(json.dumps(self._token), encoding="utf-8")

    def _login(self) -> None:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)

        url = f"{AUTHORIZE_URL}?" + urlencode({
            "response_type": "code",
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "scope": SCOPE,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
            "state": state,
        })
        print(f"Log in to TIDAL in the browser. If it doesn't open, use:\n{url}")

        self._request_token(
            grant_type="authorization_code",
            code=self._wait_for_code(url, state),
            redirect_uri=self._redirect_uri,
            code_verifier=verifier,
        )

    def _wait_for_code(self, url: str, state: str) -> str:
        redirect = urlsplit(self._redirect_uri)
        answer = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                request = urlsplit(self.path)
                if request.path.rstrip("/") != redirect.path.rstrip("/"):
                    self.send_error(404)
                    return
                answer.update(
                    {key: value[0] for key, value in parse_qs(request.query).items()})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"Done, you can close this page.")

            def log_message(self, *args):
                pass

        with HTTPServer((redirect.hostname, redirect.port or 80), Handler) as server:
            webbrowser.open(url)
            while not answer:
                server.handle_request()

        if "code" not in answer or answer.get("state") != state:
            raise PermissionError(
                f"TIDAL login failed: {answer.get('error', 'invalid answer')}")
        return answer["code"]
