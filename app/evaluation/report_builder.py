from app.domain.models import GapItem


class ReportBuilder:
    def build_item(self, gap: GapItem) -> dict:
        return {
            "gap_type": gap.gap_type,
            "answer_excerpt": gap.evidence,
            "gap_reason": "；".join(gap.missing_points),
            "severity": gap.severity,
            "is_core_gap": gap.is_core_gap,
            "confidence": gap.confidence,
            "source_refs": gap.source_refs,
            "hint": gap.hint,
        }

    def build(self, gaps: list[GapItem]) -> list[dict]:
        ordered = sorted(
            gaps,
            key=lambda item: (not item.is_core_gap, item.severity, -item.confidence),
        )
        return [self.build_item(gap) for gap in ordered]
