from __future__ import annotations

import json


class ContextBuilder:
    """Builds node-specific context instead of replaying the whole transcript."""

    def for_question(
        self,
        *,
        experience: dict,
        stage: str,
        asked_questions: list[str],
    ) -> str:
        return json.dumps(
            {
                "active_experience": experience,
                "stage": stage,
                "asked_questions": asked_questions,
            },
            ensure_ascii=False,
        )

    def for_evaluation(
        self,
        *,
        answer: str,
        rubric: list[str],
        history: list[dict],
    ) -> str:
        return json.dumps(
            {
                "answer": answer,
                "rubric": rubric,
                "relevant_history": [
                    item for item in history if item.get("relevant", False)
                ],
            },
            ensure_ascii=False,
        )

    def for_report(self, *, gaps: list[dict], answer_excerpts: list[str]) -> str:
        return json.dumps(
            {"gaps": gaps, "answer_excerpts": answer_excerpts},
            ensure_ascii=False,
        )
