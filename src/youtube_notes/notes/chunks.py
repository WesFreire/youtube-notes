from youtube_notes.ingest.models import Snippet

CHUNK_CHARS = 6000


def chunk_snippets(snippets: list[Snippet], limit: int = CHUNK_CHARS) -> list[list[Snippet]]:
    chunks: list[list[Snippet]] = []
    current: list[Snippet] = []
    size = 0
    for snippet in snippets:
        cost = len(snippet.text) + 1
        if current and size + cost > limit:
            chunks.append(current)
            current, size = [], 0
        current.append(snippet)
        size += cost
    if current:
        chunks.append(current)
    return chunks
