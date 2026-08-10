def test_vague_project_answer_creates_merged_evidence_gap():
    from app.evaluation.evaluator import AnswerEvaluator

    result = AnswerEvaluator().evaluate(
        answer="我负责把订单系统性能提升了 40%",
        project_claim="负责订单系统缓存优化",
        rubric=["说明个人贡献", "说明性能基线", "说明技术机制"],
    )

    assert result.gap_items[0].gap_type == "merged"
    assert result.gap_items[0].is_core_gap is True
    assert "个人贡献" in result.gap_items[0].missing_points


def test_complete_answer_has_no_core_gap():
    from app.evaluation.evaluator import AnswerEvaluator

    result = AnswerEvaluator().evaluate(
        answer=(
            "我负责缓存层改造，将 P99 从 120ms 降到 70ms；通过热点 key 拆分和请求合并，"
            "并用压测验证了高峰流量下的稳定性。"
        ),
        project_claim="负责订单系统缓存优化",
        rubric=["说明个人贡献", "说明性能基线", "说明技术机制"],
    )

    assert not any(item.is_core_gap for item in result.gap_items)
