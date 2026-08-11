from __future__ import annotations

from app.domain.models import AnswerEvaluation, GapItem


class AnswerEvaluator:
    """Deterministic baseline evaluator used before plugging in an LLM evaluator."""

    def evaluate(
        self,
        *,
        answer: str,
        project_claim: str,
        rubric: list[str],
    ) -> AnswerEvaluation:
        missing = []
        if not (
            any(marker in answer for marker in ("我负责", "我的工作", "个人负责"))
            and any(marker in answer for marker in ("改造", "实现", "设计", "拆分"))
        ):
            missing.append("个人贡献")
        if not any(marker in answer for marker in ("P99", "QPS", "基线", "从", "降到")):
            missing.append("性能基线")
        if not any(marker in answer for marker in ("通过", "使用", "实现", "拆分", "请求合并")):
            missing.append("技术机制")

        missing = [
            point
            for point in missing
            if any(point in rubric_item for rubric_item in rubric)
        ]
        if not missing:
            return AnswerEvaluation(covered_points=rubric, score=85)

        gap = GapItem(
            gap_type="merged",
            evidence=answer,
            missing_points=missing,
            severity="high" if len(missing) >= 2 else "medium",
            is_core_gap=True,
            confidence=0.75,
            source_refs=["answer:current", "resume:project"],
            hint="先补充个人贡献，再说明可量化基线和技术机制。",
        )
        return AnswerEvaluation(gap_items=[gap], score=45)
