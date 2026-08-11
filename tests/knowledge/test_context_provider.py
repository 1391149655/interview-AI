from pathlib import Path


def test_provider_returns_relevant_rubric_with_source():
    from app.knowledge.context_provider import LocalKnowledgeContextProvider

    provider = LocalKnowledgeContextProvider.from_directory("knowledge")
    context = provider.retrieve(
        role="backend",
        answer="????? Redis????????????",
        dimensions=["backend.redis"],
        top_k=2,
    )

    assert context.items
    assert context.items[0].source_ref
    assert "consistency" in context.items[0].matched_requirements


def test_provider_respects_top_k_and_context_budget():
    from app.knowledge.context_provider import LocalKnowledgeContextProvider

    provider = LocalKnowledgeContextProvider.from_directory("knowledge", context_budget=80)
    context = provider.retrieve(role="backend", answer="Redis database concurrency", dimensions=[], top_k=1)

    assert len(context.items) <= 1
    assert len(context.serialize()) <= 80


def test_provider_returns_empty_context_when_knowledge_is_unavailable(tmp_path: Path):
    from app.knowledge.context_provider import LocalKnowledgeContextProvider

    provider = LocalKnowledgeContextProvider.from_directory(tmp_path / "missing")

    assert not provider.retrieve(role="backend", answer="anything", dimensions=[]).items
