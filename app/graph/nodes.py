from app.graph.state import GraphState
from app.runtime.policy import RunPolicy


def followup_node(state: GraphState) -> GraphState:
    return {
        **state,
        "status": "waiting_user",
        "followup_count": state.get("followup_count", 0) + 1,
        "question": "请补充这个项目中你个人负责的具体实现和关键取舍。",
        "step_count": state.get("step_count", 0) + 1,
    }


def next_step_node(state: GraphState) -> GraphState:
    return {
        **state,
        "status": "waiting_user",
        "question": "请继续说明下一个面试环节。",
        "step_count": state.get("step_count", 0) + 1,
    }


def report_node(state: GraphState, policy: RunPolicy) -> GraphState:
    return {
        **state,
        "status": "completed",
        "report_reason": "budget_exhausted"
        if not policy.has_step_budget(state.get("step_count", 0))
        else "workflow_complete",
    }
