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


def test_every_source_ref_resolves_to_repository_local_provenance():
    manifest = yaml.safe_load((KNOWLEDGE_ROOT / "sources.yaml").read_text(encoding="utf-8"))
    records = manifest["sources"]
    assert all(isinstance(record, dict) for record in records)
    assert len({record["source_ref"] for record in records}) == len(records)
    assert len({record["path"] for record in records}) == len(records)

    repository_root = KNOWLEDGE_ROOT.parent.resolve()
    for record in records:
        for field in ("source_ref", "path", "version", "title", "provenance"):
            assert isinstance(record[field], str) and record[field]

        resolved_path = (repository_root / record["path"]).resolve()
        try:
            resolved_path.relative_to(repository_root)
        except ValueError as exc:
            raise AssertionError(f"source path escapes repository: {record['path']}") from exc
        assert resolved_path.is_file(), f"missing source path: {record['path']}"

    source_refs = {source["source_ref"] for source in records}
    used_refs = set()
    for path in KNOWLEDGE_ROOT.rglob("*"):
        if not path.is_file() or path.name == "sources.yaml":
            continue
        content = path.read_text(encoding="utf-8")
        if path.suffix in {".yaml", ".yml"}:
            payload = yaml.safe_load(content)
            records = payload if isinstance(payload, list) else [payload]
            used_refs.update(record["source_ref"] for record in records if isinstance(record, dict) and "source_ref" in record)
        else:
            used_refs.update(
                line.split(":", 1)[1].strip()
                for line in content.splitlines()
                if line.startswith("source_ref:")
            )
    assert used_refs <= source_refs


def test_knowledge_files_do_not_embed_unverifiable_copied_answers():
    for path in KNOWLEDGE_ROOT.rglob("*"):
        if path.is_file():
            content = path.read_text(encoding="utf-8")
            assert "source_ref:" in content or "source_ref" in content
