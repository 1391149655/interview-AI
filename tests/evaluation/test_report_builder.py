def test_report_contains_answer_excerpt_gap_reason_and_hint_without_full_answer():
    from app.domain.models import GapItem
    from app.evaluation.report_builder import ReportBuilder

    gap = GapItem(
        gap_type="project_evidence",
        evidence="我负责优化性能",
        missing_points=["缺少性能基线"],
        severity="high",
        is_core_gap=True,
        confidence=0.9,
        source_refs=["answer:1"],
        hint="先说明优化前后的 P99 和流量规模。",
    )

    item = ReportBuilder().build_item(gap)

    assert item["answer_excerpt"] == "我负责优化性能"
    assert item["gap_reason"] == "缺少性能基线"
    assert item["hint"] == "先说明优化前后的 P99 和流量规模。"
    assert "reference_answer" not in item
