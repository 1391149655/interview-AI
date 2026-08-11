from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, Field


class RubricHit(BaseModel):
    content: str
    source: str
    document_version: str
    chunk_id: str
    score: float = Field(ge=0.0)


class RubricRetriever:
    def __init__(self, search: Callable[[str, int], list[dict[str, Any]]]):
        self._search = search

    def search(self, query: str, *, top_k: int = 5) -> list[RubricHit]:
        return [RubricHit.model_validate(item) for item in self._search(query, top_k)]
