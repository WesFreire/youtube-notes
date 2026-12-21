from pydantic import BaseModel


class CaptionTrack(BaseModel):
    language: str
    language_code: str
    is_generated: bool


class Snippet(BaseModel):
    text: str
    start: float
    duration: float


class FetchedCaptions(BaseModel):
    video_id: str
    language: str
    language_code: str
    is_generated: bool
    snippets: list[Snippet]


class TranscriptDocument(FetchedCaptions):
    pass


class VideoMetadata(BaseModel):
    title: str
    channel: str


class MetadataDocument(BaseModel):
    video_id: str
    source_url: str
    title: str
    channel: str
