def test_question_selector_filters_by_topic_stage_and_unasked_state():
    from app.knowledge.question_selector import QuestionCandidate, QuestionSelector

    questions = [
        QuestionCandidate("q1", "redis", "implementation", "senior"),
        QuestionCandidate("q2", "redis", "implementation", "senior", asked=True),
        QuestionCandidate("q3", "kafka", "implementation", "senior"),
    ]

    result = QuestionSelector().select(
        questions,
        topic="redis",
        stage="implementation",
        difficulty="senior",
    )

    assert [item.question_id for item in result] == ["q1"]
