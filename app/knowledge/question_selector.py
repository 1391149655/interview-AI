from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionCandidate:
    question_id: str
    topic: str
    stage: str
    difficulty: str
    asked: bool = False


class QuestionSelector:
    def select(
        self,
        questions: list[QuestionCandidate],
        *,
        topic: str,
        stage: str,
        difficulty: str,
    ) -> list[QuestionCandidate]:
        return [
            question
            for question in questions
            if question.topic == topic
            and question.stage == stage
            and question.difficulty == difficulty
            and not question.asked
        ]
