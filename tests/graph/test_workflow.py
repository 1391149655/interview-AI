def test_core_gap_routes_to_followup():
    from app.graph.routing import next_after_evaluation

    assert next_after_evaluation({"evaluation": {"is_core_gap": True}}) == "followup"


def test_non_core_gap_routes_to_next_step():
    from app.graph.routing import next_after_evaluation

    assert next_after_evaluation({"evaluation": {"is_core_gap": False}}) == "next_step"


def test_workflow_builds_report_when_budget_is_exhausted():
    from app.graph.workflow import build_interview_graph
    from app.runtime.policy import RunPolicy

    graph = build_interview_graph(policy=RunPolicy(max_graph_steps=1))
    result = graph.invoke(
        {
            "step_count": 1,
            "evaluation": {"is_core_gap": False},
            "status": "running",
        }
    )

    assert result["status"] == "completed"
    assert result["report_reason"] == "budget_exhausted"


def test_workflow_records_followup_for_core_gap():
    from app.graph.workflow import build_interview_graph

    graph = build_interview_graph()
    result = graph.invoke(
        {
            "step_count": 0,
            "evaluation": {"is_core_gap": True},
            "status": "running",
            "followup_count": 0,
        }
    )

    assert result["status"] == "waiting_user"
    assert result["followup_count"] == 1
