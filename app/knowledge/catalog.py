"""Validated, local knowledge records used by the interview decision layer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class _KnowledgeRecord(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    source_ref: str = Field(min_length=1)


class RubricRecord(_KnowledgeRecord):
    dimension: str = Field(min_length=1)
    title: str = Field(min_length=1)
    requirements: list[str] = Field(min_length=1)
    evidence_requirements: list[str] = Field(min_length=1)
    weak_signals: list[str] = Field(min_length=1)
    training_type: str = Field(min_length=1)


class ConceptCard(_KnowledgeRecord):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    must_know: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)


class FollowupRule(_KnowledgeRecord):
    dimensions: list[str] = Field(default_factory=list)


class TrainingTemplate(_KnowledgeRecord):
    dimensions: list[str] = Field(default_factory=list)


KnowledgeRecord = RubricRecord | ConceptCard | FollowupRule | TrainingTemplate


class KnowledgeCatalog:
    """Load immutable records from a repository-local knowledge directory."""

    _yaml_kinds = {"rubrics": RubricRecord, "followups": FollowupRule, "training": TrainingTemplate}

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self._records: dict[str, KnowledgeRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.root.is_dir():
            raise ValueError(f"knowledge directory does not exist: {self.root}")
        for directory_name, model_type in self._yaml_kinds.items():
            directory = self.root / directory_name
            if not directory.is_dir():
                continue
            for path in sorted(directory.glob("*.yaml")) + sorted(directory.glob("*.yml")):
                payload = yaml.safe_load(path.read_text(encoding="utf-8"))
                records = payload if isinstance(payload, list) else [payload]
                for raw in records:
                    if not isinstance(raw, dict):
                        raise ValueError(f"knowledge record must be an object: {path}")
                    self._add(model_type, raw, path)
        concepts = self.root / "concepts"
        if concepts.is_dir():
            for path in sorted(concepts.rglob("*.md")):
                self._add(ConceptCard, self._parse_concept(path), path)

    def _add(self, model_type: type[KnowledgeRecord], raw: dict[str, Any], path: Path) -> None:
        try:
            record = model_type.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(f"invalid knowledge record in {path}: {exc}") from exc
        if record.id in self._records:
            raise ValueError(f"duplicate knowledge record id: {record.id}")
        self._records[record.id] = record

    @staticmethod
    def _parse_concept(path: Path) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if ":" not in line or line.startswith("#"):
                continue
            key, value = line.split(":", 1)
            if key.strip() in {"id", "version", "title", "summary", "source_ref"}:
                values[key.strip()] = value.strip().strip(" `\"")
        values.setdefault("id", path.stem)
        values.setdefault("title", path.stem)
        values.setdefault("summary", path.stem)
        values.setdefault("must_know", [])
        values.setdefault("common_mistakes", [])
        return values

    def get(self, record_id: str) -> KnowledgeRecord:
        return self._records[record_id]

    def list_dimensions(self, role: str) -> list[KnowledgeRecord]:
        prefix = f"{role}."
        return [record for record in self._records.values() if record.id.startswith(prefix)]

    def all_records(self) -> list[KnowledgeRecord]:
        return list(self._records.values())
