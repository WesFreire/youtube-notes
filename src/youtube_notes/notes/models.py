from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Subtopic(BaseModel):
    title: NonBlank
    explanation: NonBlank


class Definition(BaseModel):
    term: NonBlank
    definition: NonBlank


class Topic(BaseModel):
    title: NonBlank
    start: float = Field(ge=0)
    explanation: NonBlank
    subtopics: list[Subtopic]
    definitions: list[Definition]
    key_concepts: list[NonBlank]
    examples: list[NonBlank]


class ChunkNotes(BaseModel):
    topics: list[Topic] = Field(min_length=1)


class PackSummary(BaseModel):
    summary: NonBlank
    takeaways: list[NonBlank] = Field(min_length=1)


class Flashcard(BaseModel):
    prompt: NonBlank
    answer: NonBlank
    start: float = Field(ge=0)


class QuizItem(BaseModel):
    stem: NonBlank
    choices: list[NonBlank]
    correct_index: int
    explanation: NonBlank
    start: float = Field(ge=0)


class RecallBatch(BaseModel):
    flashcards: list[Flashcard] = Field(min_length=1)
    quizzes: list[QuizItem] = Field(min_length=1)


class StudyPack(BaseModel):
    video_id: str
    title: str
    source_url: str
    language_code: str
    summary: NonBlank
    takeaways: list[NonBlank] = Field(min_length=1)
    topics: list[Topic] = Field(min_length=1)
    flashcards: list[Flashcard] = []
    quizzes: list[QuizItem] = []
