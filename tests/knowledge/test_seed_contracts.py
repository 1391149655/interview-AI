from pathlib import Path

import pytest
import yaml


KNOWLEDGE_ROOT = Path(__file__).parents[2] / "knowledge"
EXPECTED_DIMENSIONS = {
    "backend.redis",
    "backend.rpc_reliability",
    "backend.database",
    "backend.concurrency",
    "algorithm.core",
    "agent.tool_calling",
    "agent.context_memory",
    "agent.evaluation",
    "testing.test_strategy",
    "testing.failure_injection",
}


def _yaml_records(directory: Path) -> list[dict]:
    records = []
    for path in sorted(directory.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            records.extend(payload)
        else:
            records.append(payload)
    return records


def test_seed_rubrics_cover_exactly_the_ten_versioned_dimensions():
    records = _yaml_records(KNOWLEDGE_ROOT / "rubrics")

    assert {record["id"] for record in records} == EXPECTED_DIMENSIONS
    assert len(records) == len(EXPECTED_DIMENSIONS)

    for record in records:
        assert record["version"]
        assert record["source_ref"]
        assert len(record["requirements"]) >= 3
        assert len(record["weak_signals"]) >= 2
        assert record["evidence_requirements"]
        assert record["training_type"]


def test_concept_cards_have_traceable_minimum_contract():
    paths = sorted((KNOWLEDGE_ROOT / "concepts").rglob("*.md"))
    assert {path.stem for path in paths} == {
        "redis-consistency",
        "rpc-reliability",
        "tool-calling-reliability",
        "test-pyramid",
    }

    required_sections = {
        "id:",
        "version:",
        "title:",
        "summary:",
        "## Must know",
        "## Common mistakes",
        "source_ref:",
    }
    for path in paths:
        content = path.read_text(encoding="utf-8")
        missing = [section for section in required_sections if section not in content]
        assert not missing, f"{path}: missing {missing}"


@pytest.mark.parametrize("record_type", ["followups", "training"])
def test_mapping_records_are_versioned_and_cover_seed_dimensions(record_type: str):
    records = _yaml_records(KNOWLEDGE_ROOT / record_type)
    assert records

    covered = set()
    for record in records:
        assert record["id"]
        assert record["version"]
        assert record["source_ref"]
        dimensions = record.get("dimensions") or [record.get("dimension")]
        covered.update(item for item in dimensions if item)

    assert EXPECTED_DIMENSIONS <= covered


def test_knowledge_files_do_not_embed_unverifiable_copied_answers():
    for path in KNOWLEDGE_ROOT.rglob("*"):
        if path.is_file():
            content = path.read_text(encoding="utf-8")
            assert "source_ref:" in content or "source_ref" in content
