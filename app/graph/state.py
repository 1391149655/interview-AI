from typing import TypedDict


class GraphState(TypedDict, total=False):
    step_count: int
    evaluation: dict
    status: str
    followup_count: int
    question: str
    report_reason: str

