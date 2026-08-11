from app.interview_model import InterviewerDecision, OpenAIInterviewModel


def test_model_returns_validated_decision_from_json_response():
    prompts: list[str] = []
    model = OpenAIInterviewModel(
        invoke=lambda prompt: prompts.append(prompt) or (
            '{"feedback":"指标没有量化",'
            '"next_question":"优化前后的 P99 分别是多少？",'
            '"topic":"project",'
            '"follow_up":true,'
            '"gaps":[{"gap_type":"missing_metric",'
            '"answer_excerpt":"我优化了性能",'
            '"reason":"没有基线",'
            '"severity":"medium",'
            '"hint":"补充 P99"}],'
            '"confidence":0.8}'
        )
    )

    decision = model.decide(
        resume_facts=["负责订单接口"],
        summary="候选人介绍了订单项目。",
        question="介绍项目",
        answer="我优化了性能",
        followup_count=0,
    )

    assert isinstance(decision, InterviewerDecision)
    assert decision.feedback == "指标没有量化"
    assert decision.next_question == "优化前后的 P99 分别是多少？"
    assert decision.topic == "project"
    assert decision.follow_up is True
    assert decision.gaps[0].gap_type == "missing_metric"
    assert decision.gaps[0].severity == "medium"
    assert decision.confidence == 0.8
    assert "只返回 JSON" in prompts[0]
    assert "简历事实" in prompts[0]
    assert "一个具体问题" in prompts[0]
    assert "不得与当前问题重复" in prompts[0]
    assert "feedback,next_question,topic,follow_up,gaps,confidence" in prompts[0]


def test_model_rejects_invalid_json_response():
    model = OpenAIInterviewModel(invoke=lambda _: "不是 JSON")

    assert model.decide([], "", "介绍项目", "回答", 0) is None


def test_model_returns_none_when_invoke_raises():
    def invoke(_: str) -> str:
        raise RuntimeError("model unavailable")

    model = OpenAIInterviewModel(invoke=invoke)

    assert model.decide([], "", "介绍项目", "回答", 0) is None
