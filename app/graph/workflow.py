from langgraph.graph import END, START, StateGraph

from app.graph.nodes import followup_node, next_step_node, report_node
from app.graph.routing import next_after_evaluation
from app.graph.state import GraphState
from app.runtime.policy import RunPolicy


def build_interview_graph(*, policy: RunPolicy | None = None):
    policy = policy or RunPolicy()
    builder = StateGraph(GraphState)
    builder.add_node("route_after_evaluation", lambda state: state)
    builder.add_node("followup", followup_node)
    builder.add_node("next_step", next_step_node)
    builder.add_node("report", lambda state: report_node(state, policy))
    builder.add_edge(START, "route_after_evaluation")
    builder.add_conditional_edges(
        "route_after_evaluation",
        lambda state: next_after_evaluation(state, policy),
        {
            "followup": "followup",
            "next_step": "next_step",
            "report": "report",
        },
    )
    builder.add_edge("followup", END)
    builder.add_edge("next_step", END)
    builder.add_edge("report", END)
    return builder.compile()
