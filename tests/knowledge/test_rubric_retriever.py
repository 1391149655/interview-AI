def test_rubric_retriever_preserves_provenance():
    from app.knowledge.rubric_retriever import RubricRetriever

    retriever = RubricRetriever(
        search=lambda query, top_k: [
            {
                "content": "需要解释缓存击穿",
                "source": "redis-rubric.md",
                "document_version": "v1",
                "chunk_id": "chunk-1",
                "score": 0.91,
            }
        ][:top_k]
    )

    result = retriever.search("Redis 缓存", top_k=1)

    assert result[0].source == "redis-rubric.md"
    assert result[0].chunk_id == "chunk-1"
    assert result[0].score == 0.91
