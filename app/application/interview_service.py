from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

from app.domain.models import ExperienceItem, InterviewState
from app.evaluation.evaluator import AnswerEvaluator
from app.evaluation.report_builder import ReportBuilder
from app.interview_model import InterviewerDecision
from app.observability import Observer
from app.runtime.policy import RunPolicy


INTRODUCTION_SUMMARY_MAX_CHARS = 1200


class InterviewerModel(Protocol):
    def decide(
        self,
        *,
        resume_facts: list[str],
        summary: str,
        question: str,
        answer: str,
        followup_count: int,
    ) -> InterviewerDecision | None: ...


@dataclass
class InterviewResponse:
    text: str
    status: str
    stage: str
    report_items: list[dict]


class InterviewService:
    """Resume-driven interview application service used by existing API routes."""

    def __init__(
        self,
        *,
        resume_loader: Callable[[str], str | None],
        policy: RunPolicy | None = None,
        observer: Observer | None = None,
        interviewer_model: InterviewerModel | None = None,
    ):
        self._resume_loader = resume_loader
        self._policy = policy or RunPolicy()
        self._observer = observer or Observer()
        self._interviewer_model = interviewer_model
        self._states: dict[str, InterviewState] = {}
        self._introduction_summaries: dict[str, str] = {}
        self._evaluator = AnswerEvaluator()
        self._report_builder = ReportBuilder()

    def handle(self, session_id: str, query: str) -> InterviewResponse:
        self._observer.record(
            "interview.handle",
            {"session_id": session_id, "query_length": len(query)},
        )
        resume = self._resume_loader(session_id)
        if not resume:
            return InterviewResponse(
                text="请先上传简历，我会只围绕简历中的项目和技术经历进行面试。",
                status="blocked",
                stage="project",
                report_items=[],
            )

        state = self._states.get(session_id)
        if state is None:
            state = InterviewState.new(session_id, f"resume:{session_id}")
            state.experience_items = [
                ExperienceItem(
                    experience_id=f"experience:{session_id}:1",
                    title="简历项目",
                    summary=resume[:500],
                    source_ref=f"resume:{session_id}",
                )
            ]
            state.current_question = (
                "面试现在开始。请先做一个 1—2 分钟的自我介绍，"
                "重点说明与你简历最相关的项目、职责和技术方向。"
            )
            state.asked_questions.append(state.current_question)
            self._states[session_id] = state
            return self._response(state)

        state.candidate_answer = query
        evaluation = self._evaluator.evaluate(
            answer=query,
            project_claim=state.experience_items[0].summary,
            rubric=["说明个人贡献", "说明性能基线", "说明技术机制"],
        )
        state.evaluation = evaluation
        state.report_items.extend(self._report_builder.build(evaluation.gap_items))

        decision_response = self._handle_self_introduction(
            session_id=session_id,
            state=state,
            answer=query,
        )
        if decision_response is not None:
            return decision_response

        has_core_gap = any(item.is_core_gap for item in evaluation.gap_items)
        if has_core_gap and self._policy.can_follow_up(state.followup_count):
            state.followup_count += 1
            state.current_question = (
                "请补充这个项目中你个人负责的具体实现、数据基线和技术取舍。"
            )
            state.asked_questions.append(state.current_question)
            return self._response(state)

        state.stage_step = "contribution"
        state.current_question = "请继续说明你在这个项目中的个人贡献和关键技术实现。"
        state.asked_questions.append(state.current_question)
        return self._response(state)

    def report(self, session_id: str) -> list[dict]:
        state = self._states.get(session_id)
        return state.report_items if state else []

    def reset_session(self, session_id: str) -> None:
        self._states.pop(session_id, None)
        self._introduction_summaries.pop(session_id, None)

    def _handle_self_introduction(
        self,
        *,
        session_id: str,
        state: InterviewState,
        answer: str,
    ) -> InterviewResponse | None:
        if session_id in self._introduction_summaries:
            return None

        self._introduction_summaries[session_id] = answer[
            :INTRODUCTION_SUMMARY_MAX_CHARS
        ]
        if self._interviewer_model is None:
            return None

        summary = self._introduction_summaries[session_id]
        try:
            decision = self._interviewer_model.decide(
                resume_facts=[item.summary for item in state.experience_items],
                summary=summary,
                question=state.current_question or "",
                answer=summary,
                followup_count=state.followup_count,
            )
        except Exception:
            return None
        if decision is None:
            return None
        if decision.follow_up and not self._policy.can_follow_up(state.followup_count):
            return None

        state.report_items.extend(self._build_model_report_items(decision))
        if decision.follow_up:
            state.followup_count += 1
        state.current_question = decision.next_question
        state.asked_questions.append(state.current_question)
        text = decision.next_question
        if decision.feedback.strip():
            text = f"{decision.feedback}\n\n{decision.next_question}"
        return self._response(state, text=text)

    @staticmethod
    def _build_model_report_items(decision: InterviewerDecision) -> list[dict]:
        return [
            {
                "gap_type": gap.gap_type,
                "answer_excerpt": gap.answer_excerpt,
                "gap_reason": gap.reason,
                "severity": gap.severity,
                "hint": gap.hint,
                "confidence": decision.confidence,
            }
            for gap in decision.gaps
        ]

    @staticmethod
    def _response(
        state: InterviewState,
        *,
        text: str | None = None,
    ) -> InterviewResponse:
        return InterviewResponse(
            text=text or state.current_question or "请继续回答。",
            status="waiting_user",
            stage=state.stage,
            report_items=state.report_items,
        )
