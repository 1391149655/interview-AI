from pydantic import BaseModel, Field


class RunPolicy(BaseModel):
    max_graph_steps: int = Field(default=20, ge=1, le=100)
    max_followups_per_gap: int = Field(default=2, ge=0, le=8)
    max_tool_calls: int = Field(default=8, ge=0, le=100)
    request_timeout_seconds: int = Field(default=90, ge=1, le=900)
    node_timeout_seconds: int = Field(default=30, ge=1, le=300)
    max_output_tokens: int = Field(default=1800, ge=1, le=100_000)
    max_cost_usd: float = Field(default=0.10, ge=0.0, le=100.0)

    def can_follow_up(self, current_count: int) -> bool:
        return current_count < self.max_followups_per_gap

    def has_step_budget(self, completed_steps: int) -> bool:
        return completed_steps < self.max_graph_steps
