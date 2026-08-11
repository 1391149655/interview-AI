import pytest


def test_run_policy_rejects_excessive_followups():
    from app.runtime.policy import RunPolicy

    with pytest.raises(ValueError):
        RunPolicy(max_followups_per_gap=9)


def test_run_policy_allows_next_followup_until_limit():
    from app.runtime.policy import RunPolicy

    policy = RunPolicy(max_followups_per_gap=2)

    assert policy.can_follow_up(0) is True
    assert policy.can_follow_up(1) is True
    assert policy.can_follow_up(2) is False


def test_run_policy_stops_when_graph_step_budget_is_exhausted():
    from app.runtime.policy import RunPolicy

    policy = RunPolicy(max_graph_steps=3)

    assert policy.has_step_budget(2) is True
    assert policy.has_step_budget(3) is False
