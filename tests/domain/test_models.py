import json


def test_interview_state_is_json_serializable():
    from app.domain.models import InterviewState

    state = InterviewState.new("session-1", "resume-1")

    payload = state.model_dump(mode="json")

    assert state.session_id == "session-1"
    assert state.status == "running"
    assert json.loads(json.dumps(payload))["resume_id"] == "resume-1"


def test_gap_item_preserves_answer_evidence_and_sources():
    from app.domain.models import GapItem

    gap = GapItem(
        gap_type="project_evidence",
        evidence="我负责把接口性能提升了 40%",
        missing_points=["缺少优化前后的基线"],
        severity="high",
        is_core_gap=True,
        confidence=0.9,
        source_refs=["resume:experience-1"],
    )

    assert gap.is_core_gap is True
    assert gap.source_refs == ["resume:experience-1"]
