"""Request building and response parsing for the (unofficial) Shazam service."""

import json
import time
import uuid
from urllib.parse import quote

SPOTIFY_SEARCH = "https://open.spotify.com/search/"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Accept-Language": "en-US",
    "User-Agent": "Zamify/0.1",
}


def request_url() -> str:
    # Fresh ids per request, so lookups are not tied together by an identifier.
    return (
        "https://amp.shazam.com/discovery/v5/en-US/GB/iphone/-/tag/"
        f"{str(uuid.uuid4()).upper()}/{str(uuid.uuid4()).upper()}"
        "?sync=true&webv3=true&sampling=true&connected=&shazamapiversion=v3"
        "&sharehub=true&hubv5minorversion=v5.1&hidelb=true&video=v3"
    )


def request_body(uri: str, sample_ms: int) -> bytes:
    # Timezone and location are deliberately neutral constants.
    return json.dumps(
        {
            "timezone": "Etc/UTC",
            "signature": {"uri": uri, "samplems": sample_ms},
            "timestamp": int(time.time() * 1000),
            "context": {},
            "geolocation": {},
        }
    ).encode()


def _web_url(value) -> str:
    return value if isinstance(value, str) and value.startswith("https://") else ""


def spotify_app_uri(url: str) -> str:
    """The desktop app's equivalent of a Spotify web search, or "" if it is none."""
    if not url.startswith(SPOTIFY_SEARCH):
        return ""
    return "spotify:search:" + url.removeprefix(SPOTIFY_SEARCH)


def parse_response(payload: bytes) -> dict | None:
    """Extract the matched track, or None if the service knew no match.

    Raises ValueError if the payload is not a recognisable answer.
    """
    data = json.loads(payload)
    if not isinstance(data, dict) or not ("matches" in data or "track" in data):
        raise ValueError("unexpected answer from the recognition service")
    track = data.get("track")
    if not track:
        return None

    metadata = {}
    for section in track.get("sections") or []:
        for item in section.get("metadata") or []:
            metadata.setdefault(item.get("title"), item.get("text"))

    title = track.get("title") or "Unknown title"
    artist = track.get("subtitle") or "Unknown artist"
    images = track.get("images") or {}
    query = quote(f"{artist} {title}", safe="")
    return {
        "key": str(track.get("key") or f"{artist}/{title}"),
        "title": title,
        "artist": artist,
        "album": metadata.get("Album") or "",
        "year": metadata.get("Released") or "",
        "genre": (track.get("genres") or {}).get("primary") or "",
        "cover": _web_url(images.get("coverarthq") or images.get("coverart")),
        "shazamUrl": _web_url(track.get("url")),
        "youtubeUrl": f"https://www.youtube.com/results?search_query={query}",
        "spotifyUrl": SPOTIFY_SEARCH + query,
    }
