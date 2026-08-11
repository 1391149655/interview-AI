from pathlib import Path

import pytest


def test_catalog_loads_versioned_rubrics_and_lists_by_role():
    from app.knowledge.catalog import KnowledgeCatalog

    catalog = KnowledgeCatalog("knowledge")
    item = catalog.get("backend.redis")

    assert item.version == "1.0"
    assert "consistency" in item.requirements
    assert "agent.tool_calling" in {record.id for record in catalog.list_dimensions("agent")}


def test_catalog_rejects_duplicate_ids(tmp_path: Path):
    rubrics = tmp_path / "rubrics"
    rubrics.mkdir()
    record = """
id: duplicate
version: '1.0'
dimension: backend
title: Duplicate
requirements: [one]
evidence_requirements: [example]
weak_signals: [vague]
training_type: fundamentals
source_ref: internal/test
"""
    (rubrics / "a.yaml").write_text(record, encoding="utf-8")
    (rubrics / "b.yaml").write_text(record, encoding="utf-8")

    from app.knowledge.catalog import KnowledgeCatalog

    with pytest.raises(ValueError, match="duplicate"):
        KnowledgeCatalog(tmp_path)


def test_catalog_rejects_missing_source_ref(tmp_path: Path):
    rubrics = tmp_path / "rubrics"
    rubrics.mkdir()
    (rubrics / "broken.yaml").write_text(
        """
id: broken
version: '1.0'
dimension: backend
title: Broken
requirements: [one]
evidence_requirements: [example]
weak_signals: [vague]
training_type: fundamentals
""",
        encoding="utf-8",
    )

    from app.knowledge.catalog import KnowledgeCatalog

