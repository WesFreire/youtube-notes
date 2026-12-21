import json
from typing import Protocol
from urllib.parse import urlencode
from urllib.request import urlopen

from youtube_notes.ingest.models import VideoMetadata


class MetadataClient(Protocol):
    def fetch(self, video_id: str) -> VideoMetadata | None: ...


class YoutubeOEmbedClient:
    def fetch(self, video_id: str) -> VideoMetadata | None:
        query = urlencode(
            {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
        )
        with urlopen(f"https://www.youtube.com/oembed?{query}", timeout=10) as resp:
            data = json.load(resp)
        return VideoMetadata(title=data["title"], channel=data["author_name"])
