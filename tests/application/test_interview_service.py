def test_service_starts_resume_driven_interview():
    from app.application.interview_service import InterviewService

    service = InterviewService(resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化")

    result = service.handle("session-1", "你好")

    assert result.status == "waiting_user"
    assert "项目概述" in result.text


def test_service_records_gap_and_returns_followup():
    from app.application.interview_service import InterviewService

    service = InterviewService(resume_loader=lambda _: "订单系统项目，使用 Redis 做缓存优化")
    service.handle("session-1", "你好")

    result = service.handle("session-1", "我负责把订单系统性能提升了 40%")

    assert result.status == "waiting_user"
    assert result.report_items
    assert "个人贡献" in result.report_items[0]["gap_reason"]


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

    service.handle("session-1", "你好")

    assert observer.count("interview.handle") == 1
