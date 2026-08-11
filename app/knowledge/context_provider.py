"""Bounded, deterministic retrieval over the local knowledge catalog."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.knowledge.catalog import KnowledgeCatalog, RubricRecord


@dataclass(frozen=True)
class KnowledgeContextItem:
    record_id: str
    source_ref: str
    version: str
    matched_requirements: tuple[str, ...]
    weak_signals: tuple[str, ...]


@dataclass(frozen=True)
class KnowledgeContext:
    items: tuple[KnowledgeContextItem, ...] = ()

    def serialize(self) -> str:
        return "\n".join(
            f"{item.record_id}@{item.version} source={item.source_ref}; requirements={','.join(item.matched_requirements)}; weak_signals={','.join(item.weak_signals)}"
            for item in self.items
        )


class LocalKnowledgeContextProvider:
    def __init__(self, catalog: KnowledgeCatalog | None, context_budget: int = 1200):
        self.catalog = catalog
        self.context_budget = max(0, context_budget)

    @classmethod
    def from_directory(cls, root: str | Path, context_budget: int = 1200):
        try:
            catalog = KnowledgeCatalog(root)
        except (OSError, ValueError):
            catalog = None
        return cls(catalog, context_budget)

    def retrieve(self, *, role: str, answer: str, dimensions: list[str], top_k: int = 3) -> KnowledgeContext:
        if self.catalog is None or top_k <= 0 or self.context_budget <= 0:
            return KnowledgeContext()
        terms = set(re.findall(r"[a-z][a-z0-9_]+|[\u4e00-\u9fff]", answer.lower()))
        requested = set(dimensions)
        candidates = []
        for record in self.catalog.all_records():
            if not isinstance(record, RubricRecord) or not (record.id.startswith(f"{role}.") or record.id in requested):
                continue
            exact = record.id in requested
            matched = tuple(record.requirements) if exact else tuple(req for req in record.requirements if req.lower() in terms or req in answer)
            score = (100 if exact else 0) + len(matched) * 10
            candidates.append((score, record.id, record, matched))
        candidates.sort(key=lambda item: (-item[0], item[1]))
        selected = []
        used = 0
        for _, _, record, matched in candidates[:top_k]:
            item = KnowledgeContextItem(record.id, record.source_ref, record.version, matched, tuple(record.weak_signals))
            line = KnowledgeContext((item,)).serialize()
            if used + len(line) + (1 if selected else 0) > self.context_budget:
                continue
            selected.append(item)
            used += len(line) + (1 if selected else 0)
        return KnowledgeContext(tuple(selected))
