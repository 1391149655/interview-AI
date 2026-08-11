def test_service_starts_by_inviting_a_self_introduction():
    from app.application.interview_service import InterviewService

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化"
    )

    result = service.handle("session-1", "开始面试")

    assert result.status == "waiting_user"
    assert "自我介绍" in result.text


def test_self_introduction_uses_injected_model_for_feedback_and_next_question():
    from app.application.interview_service import InterviewService
    from app.interview_model import InterviewerDecision

    class FakeInterviewModel:
        def __init__(self):
            self.calls = []

        def decide(self, **kwargs):
            self.calls.append(kwargs)
            return InterviewerDecision(
                feedback="你的自我介绍提到了 Redis 缓存，但没有说明一致性方案。",
                next_question="你提到 Redis 缓存，请说明缓存一致性如何处理？",
                topic="project",
                follow_up=True,
                gaps=[],
                confidence=0.9,
            )

    model = FakeInterviewModel()
    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化",
        interviewer_model=model,
    )
    service.handle("session-1", "开始面试")

    response = service.handle(
        "session-1",
        "我负责订单系统，优化了 Redis 缓存和接口性能。",
    )

    assert response.stage == "project"
    assert "没有说明一致性方案" in response.text
    assert "缓存一致性如何处理" in response.text
    assert model.calls[0]["answer"] == "我负责订单系统，优化了 Redis 缓存和接口性能。"

    service.handle("session-1", "后续我会补充缓存失效策略。")

    assert len(model.calls) == 1


def test_self_introduction_summary_is_bounded_before_model_context():
    from app.application.interview_service import InterviewService
    from app.interview_model import InterviewerDecision

    class FakeInterviewModel:
        def __init__(self):
            self.summary = ""
            self.answer = ""

        def decide(self, **kwargs):
            self.summary = kwargs["summary"]
            self.answer = kwargs["answer"]
            return InterviewerDecision(
                feedback="",
                next_question="请说明项目的核心挑战。",
                topic="project",
                follow_up=False,
                gaps=[],
                confidence=0.9,
            )

    model = FakeInterviewModel()
    service = InterviewService(
        resume_loader=lambda _: "订单系统项目",
        interviewer_model=model,
    )
    service.handle("session-1", "开始面试")

    introduction = "我负责订单系统。" * 500
    service.handle("session-1", introduction)

    assert model.summary == introduction[:1200]
    assert model.answer == introduction[:1200]


def test_model_gap_is_merged_with_rule_report_items():
    from app.application.interview_service import InterviewService
    from app.interview_model import DecisionGap, InterviewerDecision

    class GapDecisionModel:
        def decide(self, **_kwargs):
            return InterviewerDecision(
                feedback="",
                next_question="请给出性能优化前后的 P99 和 QPS 基线。",
                topic="project",
                follow_up=True,
                gaps=[
                    DecisionGap(
                        gap_type="missing_metric",
                        answer_excerpt="我优化了性能",
                        reason="没有提供量化基线",
                        severity="medium",
                        hint="补充 P99 和 QPS。",
                    )
                ],
                confidence=0.8,
            )

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化",
        interviewer_model=GapDecisionModel(),
    )
    service.handle("session-1", "开始面试")

    response = service.handle("session-1", "我优化了性能")

    model_item = next(
        item for item in response.report_items if item["gap_type"] == "missing_metric"
    )
    assert model_item == {
        "gap_type": "missing_metric",
        "answer_excerpt": "我优化了性能",
        "gap_reason": "没有提供量化基线",
        "severity": "medium",
        "hint": "补充 P99 和 QPS。",
        "confidence": 0.8,
    }
    assert any(item["gap_type"] == "merged" for item in response.report_items)


def test_model_followup_over_policy_falls_back_to_rule_question_and_report():
    from app.application.interview_service import InterviewService
    from app.interview_model import InterviewerDecision
    from app.runtime.policy import RunPolicy

    class OverBudgetModel:
        def decide(self, **_kwargs):
            return InterviewerDecision(
                feedback="模型反馈",
                next_question="这道问题不应在预算耗尽后出现。",
                topic="project",
                follow_up=True,
                gaps=[],
                confidence=0.9,
            )

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化",
        interviewer_model=OverBudgetModel(),
        policy=RunPolicy(max_followups_per_gap=0),
    )
    service.handle("session-1", "开始面试")

    response = service.handle("session-1", "我优化了性能")

    assert response.status == "waiting_user"
    assert "这道问题不应在预算耗尽后出现" not in response.text
    assert any(item["gap_type"] == "merged" for item in response.report_items)


def test_none_model_decision_falls_back_to_a_rule_question():
    from app.application.interview_service import InterviewService

    class NoneDecisionModel:
        def decide(self, **_kwargs):
            return None

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化",
        interviewer_model=NoneDecisionModel(),
    )
    service.handle("session-1", "开始面试")

    response = service.handle("session-1", "我负责订单系统的接口优化。")

    assert response.status == "waiting_user"
    assert response.text


def test_model_exception_falls_back_to_a_rule_question():
    from app.application.interview_service import InterviewService

    class RaisingModel:
        def decide(self, **_kwargs):
            raise RuntimeError("model unavailable")

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化",
        interviewer_model=RaisingModel(),
    )
    service.handle("session-1", "开始面试")

    response = service.handle("session-1", "我负责订单系统的接口优化。")

    assert response.status == "waiting_user"
    assert response.text


def test_reset_session_starts_with_self_introduction_again():
    from app.application.interview_service import InterviewService

    service = InterviewService(resume_loader=lambda _: "订单系统项目")
    service.handle("session-1", "开始面试")
    service.reset_session("session-1")

    response = service.handle("session-1", "重新开始")

    assert "自我介绍" in response.text


def test_service_records_gap_and_returns_followup():
    from app.application.interview_service import InterviewService

    service = InterviewService(
        resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化"
    )
    service.handle("session-1", "开始面试")

    result = service.handle("session-1", "我负责把订单系统性能提升了 40%")

    assert result.status == "waiting_user"
    assert result.report_items


def test_service_rejects_interview_without_resume():
    from app.application.interview_service import InterviewService

    result = InterviewService(resume_loader=lambda _: None).handle("session-1", "开始")

    assert result.status == "blocked"
    assert "简历" in result.text


def test_service_records_interview_event():
    from app.application.interview_service import InterviewService
    from app.observability import Observer

    observer = Observer()
    service = InterviewService(
        resume_loader=lambda _: "订单系统项目",
        observer=observer,
    )

    service.handle("session-1", "开始面试")

    assert observer.count("interview.handle") == 1
