def test_evaluation_context_contains_only_relevant_material():
    from app.runtime.context import ContextBuilder

    context = ContextBuilder().for_evaluation(
        answer="我使用 Redis 做了缓存",
        rubric=["说明缓存击穿处理"],
        history=[{"content": "无关的自我介绍"}],
    )

    assert "缓存击穿" in context
    assert "无关的自我介绍" not in context


def test_question_context_contains_active_experience_and_stage():
    from app.runtime.context import ContextBuilder

    context = ContextBuilder().for_question(
        experience={"title": "订单系统", "summary": "负责缓存优化"},
        stage="implementation",
        asked_questions=["项目规模是多少？"],
    )

    assert "订单系统" in context
    assert "implementation" in context
    assert "项目规模是多少" in context
