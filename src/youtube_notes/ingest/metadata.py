import json
from typing import Protocol
from urllib.parse import urlencode
from urllib.request import urlopen

from youtube_notes.ingest.models import VideoMetadata


class MetadataClient(Protocol):
    def fetch(self, video_id: str) -> VideoMetadata | None: ...


class YoutubeOEmbedClient:
    def __init__(self, opener=urlopen) -> None:
        self._open = opener

    def fetch(self, video_id: str) -> VideoMetadata | None:
        query = urlencode(
            {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
        )
        try:
            with self._open(
                f"https://www.youtube.com/oembed?{query}", timeout=10
            ) as resp:
                data = json.load(resp)
            return VideoMetadata(title=data["title"], channel=data["author_name"])
        except Exception:
            return None
