from __future__ import annotations

import uuid

from evaluation.capability_projection import CapabilityProjector
from evaluation.contribution_ledger import AbilityContributionEvent, CapabilityContributionLedger
from evaluation.score_normalizer import ScoreNormalizer


class OracleJudgeEngine:
    def __init__(self, ledger: CapabilityContributionLedger | None = None) -> None:
        self.ledger = ledger or CapabilityContributionLedger()
        self.normalizer = ScoreNormalizer()
        self.projector = CapabilityProjector()

    def record_question_score(
        self,
        candidate_id: str,
        assessment_id: str,
        question_id: str,
        atom_weights: dict[int, float],
        raw_score: float,
        evidence_id: str,
    ) -> dict[str, tuple[float, ...]]:
        normalized = self.normalizer.normalize(raw_score)
        for atom_id, weight in atom_weights.items():
            self.ledger.append(
                AbilityContributionEvent(
                    event_id=str(uuid.uuid4()),
                    candidate_id=candidate_id,
                    assessment_id=assessment_id,
                    question_id=question_id,
                    atom_id=atom_id,
                    normalized_score=normalized,
                    weight=weight,
                    evidence_id=evidence_id,
                )
            )
        return self.projector.project_all(self.ledger.active_events_for_candidate(candidate_id))
