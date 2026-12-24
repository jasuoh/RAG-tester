"""Data exchanged between the stages."""

import uuid

from pydantic import BaseModel, Field


class MinimalSource(BaseModel):
    """A character range in a corpus file."""

    file_path: str
    first_character_index: int
    last_character_index: int


class UnansweredQuestion(BaseModel):
    """A question."""

    question_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question: str


class AnsweredQuestion(UnansweredQuestion):
    """A question with its reference answer."""

    sources: list[MinimalSource]
    answer: str


class RagDataset(BaseModel):
    """A list of questions."""

    rag_questions: list[AnsweredQuestion | UnansweredQuestion]


class MinimalSearchResults(BaseModel):
    """Sources found for one question."""

    question_id: str
    question: str
    retrieved_sources: list[MinimalSource]


class MinimalAnswer(MinimalSearchResults):
    """Sources and answer for one question."""

    answer: str


class StudentSearchResults(BaseModel):
    """Search output file."""

    search_results: list[MinimalSearchResults]
    k: int


class StudentSearchResultsAndAnswer(BaseModel):
    """Answer output file."""

    search_results: list[MinimalAnswer]
    k: int


class Chunk(MinimalSource):
    """An indexed range with its words."""

    words: list[str]


class IndexedFile(BaseModel):
    """All chunks of one file version."""

    digest: str
    chunks: list[Chunk]


class Index(BaseModel):
    """The saved index."""

    max_chunk_size: int
    files: dict[str, IndexedFile]
