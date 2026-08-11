from app.runtime.policy import RunPolicy


def next_after_evaluation(state: dict, policy: RunPolicy | None = None) -> str:
    policy = policy or RunPolicy()
    if not policy.has_step_budget(state.get("step_count", 0)):
        return "report"

    evaluation = state.get("evaluation") or {}
    followup_count = state.get("followup_count", 0)
    if evaluation.get("is_core_gap", False) and policy.can_follow_up(followup_count):
        return "followup"
    return "next_step"
