from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable


ALLOWED_TOPICS = {"project", "fundamentals", "role_specialty", "cross_validation"}
ALLOWED_SEVERITIES = {"low", "medium", "high"}


@dataclass
class DecisionGap:
    gap_type: str
    answer_excerpt: str
    reason: str
    severity: str
    hint: str


@dataclass
class InterviewerDecision:
    feedback: str
    next_question: str
    topic: str
    follow_up: bool
    gaps: list[DecisionGap]
    confidence: float


class OpenAIInterviewModel:
    def __init__(self, invoke: Callable[[str], str]):
        self._invoke = invoke

    def decide(
        self,
        resume_facts: list[str],
        summary: str,
        question: str,
        answer: str,
        followup_count: int,
    ) -> InterviewerDecision | None:
        try:
            response = self._invoke(
                self._build_prompt(
                    resume_facts,
                    summary,
                    question,
                    answer,
                    followup_count,
                )
            )
            return self._parse_decision(json.loads(response))
        except Exception:
            return None

    @staticmethod
    def _build_prompt(
        resume_facts: list[str],
        summary: str,
        question: str,
        answer: str,
        followup_count: int,
    ) -> str:
        return f"""你是技术面试官。请根据候选人的简历事实和本轮回答作出下一步面试决策。

只返回 JSON，不要 Markdown、解释或其他文本。
只能以简历事实为依据，不得把简历事实以外的内容当成事实。
next_question 必须是一个具体问题，不得与当前问题重复，也不得与摘要中的既往问题重复。
JSON 必须包含字段：feedback,next_question,topic,follow_up,gaps,confidence。
topic 只能是 project、fundamentals、role_specialty、cross_validation。
gaps 中每项必须包含 gap_type、answer_excerpt、reason、severity、hint；severity 只能是 low、medium、high。
confidence 必须是 0 到 1 之间的数字。

简历事实：{json.dumps(resume_facts, ensure_ascii=False)}
面试摘要：{summary}
当前问题：{question}
候选人回答：{answer}
已追问次数：{followup_count}
"""

    @staticmethod
    def _parse_decision(payload: object) -> InterviewerDecision | None:
        if not isinstance(payload, dict):
            return None

        feedback = payload.get("feedback")
        next_question = payload.get("next_question")
        topic = payload.get("topic")
        follow_up = payload.get("follow_up")
        gaps_payload = payload.get("gaps")
        confidence = payload.get("confidence")

        if not all(isinstance(value, str) for value in (feedback, next_question, topic)):
            return None
        if not next_question.strip() or topic not in ALLOWED_TOPICS:
            return None
        if not isinstance(follow_up, bool) or not isinstance(gaps_payload, list):
            return None
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            return None
        if not 0 <= confidence <= 1:
            return None

        gaps: list[DecisionGap] = []
        for gap_payload in gaps_payload:
            gap = OpenAIInterviewModel._parse_gap(gap_payload)
            if gap is None:
                return None
            gaps.append(gap)

        return InterviewerDecision(
            feedback=feedback,
            next_question=next_question,
            topic=topic,
            follow_up=follow_up,
            gaps=gaps,
            confidence=confidence,
        )

    @staticmethod
    def _parse_gap(payload: object) -> DecisionGap | None:
        if not isinstance(payload, dict):
            return None

        gap_type = payload.get("gap_type")
        answer_excerpt = payload.get("answer_excerpt")
        reason = payload.get("reason")
        severity = payload.get("severity")
        hint = payload.get("hint")

        if not all(
            isinstance(value, str)
            for value in (gap_type, answer_excerpt, reason, severity, hint)
        ):
            return None
        if severity not in ALLOWED_SEVERITIES:
            return None

        return DecisionGap(
            gap_type=gap_type,
            answer_excerpt=answer_excerpt,
            reason=reason,
            severity=severity,
            hint=hint,
        )
