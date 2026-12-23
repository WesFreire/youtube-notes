import json

from youtube_notes.notes.models import Topic

RECALL_CHARS = 12000


def batch_topics(topics: list[Topic], limit: int = RECALL_CHARS) -> list[list[Topic]]:
    batches: list[list[Topic]] = []
    current: list[Topic] = []
    size = 0
    for topic in topics:
        cost = len(json.dumps(topic.model_dump(), ensure_ascii=False)) + 2
        if current and size + cost > limit:
            batches.append(current)
            current, size = [], 0
        current.append(topic)
        size += cost
    if current:
        batches.append(current)
    return batches
