from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class LedgerEventType(str, Enum):
    CONTRIBUTION_RECORDED = "CONTRIBUTION_RECORDED"
    ASSESSMENT_SUPERSEDED = "ASSESSMENT_SUPERSEDED"
    REPLAY_CHECKPOINT_CREATED = "REPLAY_CHECKPOINT_CREATED"


@dataclass(frozen=True)
class AbilityContributionEvent:
    event_id: str
    candidate_id: str
    assessment_id: str
    question_id: str
    atom_id: int
    normalized_score: float
    weight: float
    evidence_id: str
    version: int = 1
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def contribution_score(self) -> float:
        return self.normalized_score * self.weight


@dataclass(frozen=True)
class LedgerEvent:
    sequence: int
    event_type: LedgerEventType
    candidate_id: str
    assessment_id: str
    payload: dict
    trace_id: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ContributionSnapshot:
    candidate_id: str
    active_contributions: dict[tuple[str, str, int], AbilityContributionEvent] = field(default_factory=dict)
    inactive_assessments: set[str] = field(default_factory=set)

    def active_events(self) -> list[AbilityContributionEvent]:
        return list(self.active_contributions.values())


class CapabilityContributionLedger:
    """append-only 的 event sourcing 贡献账本。

    旧 contribution 不做原地覆盖。重做 assessment 时先追加
    ASSESSMENT_SUPERSEDED，再追加新的 active contribution version。
    replay 时只投影当前有效贡献，保留完整审计轨迹。
    """

    def __init__(self) -> None:
        self._event_log: list[LedgerEvent] = []
        self._sequence = 0

    @property
    def event_log(self) -> tuple[LedgerEvent, ...]:
        return tuple(self._event_log)

    def record_contribution(self, contribution: AbilityContributionEvent, trace_id: str) -> LedgerEvent:
        self._validate_contribution(contribution)
        return self._append(
            event_type=LedgerEventType.CONTRIBUTION_RECORDED,
            candidate_id=contribution.candidate_id,
            assessment_id=contribution.assessment_id,
            payload={"contribution": contribution},
            trace_id=trace_id,
        )

    def supersede_assessment(self, candidate_id: str, assessment_id: str, trace_id: str, reason: str) -> LedgerEvent:
        return self._append(
            event_type=LedgerEventType.ASSESSMENT_SUPERSEDED,
            candidate_id=candidate_id,
            assessment_id=assessment_id,
            payload={"reason": reason},
            trace_id=trace_id,
        )

    def create_replay_checkpoint(self, candidate_id: str, assessment_id: str, trace_id: str) -> LedgerEvent:
        snapshot = self.replay_candidate(candidate_id)
        return self._append(
            event_type=LedgerEventType.REPLAY_CHECKPOINT_CREATED,
            candidate_id=candidate_id,
            assessment_id=assessment_id,
            payload={
                "active_contribution_count": len(snapshot.active_contributions),
                "inactive_assessments": sorted(snapshot.inactive_assessments),
            },
            trace_id=trace_id,
        )

    def replay_candidate(self, candidate_id: str) -> ContributionSnapshot:
        snapshot = ContributionSnapshot(candidate_id=candidate_id)
        for event in self._event_log:
            if event.candidate_id != candidate_id:
                continue
            if event.event_type == LedgerEventType.ASSESSMENT_SUPERSEDED:
                snapshot.inactive_assessments.add(event.assessment_id)
                snapshot.active_contributions = {
                    key: value
                    for key, value in snapshot.active_contributions.items()
                    if value.assessment_id != event.assessment_id
                }
            elif event.event_type == LedgerEventType.CONTRIBUTION_RECORDED:
                contribution = event.payload["contribution"]
                if contribution.assessment_id in snapshot.inactive_assessments:
                    snapshot.inactive_assessments.remove(contribution.assessment_id)
                key = (contribution.assessment_id, contribution.question_id, contribution.atom_id)
                snapshot.active_contributions[key] = contribution
        return snapshot

    def active_events_for_candidate(self, candidate_id: str) -> list[AbilityContributionEvent]:
        return self.replay_candidate(candidate_id).active_events()

    def deactivate_assessment(self, candidate_id: str, assessment_id: str) -> None:
        self.supersede_assessment(
            candidate_id=candidate_id,
            assessment_id=assessment_id,
            trace_id="legacy-deactivate-assessment",
            reason="legacy API compatibility",
        )

    def append(self, event: AbilityContributionEvent) -> None:
        self.record_contribution(event, trace_id="legacy-append")

    def _append(self, event_type: LedgerEventType, candidate_id: str, assessment_id: str, payload: dict, trace_id: str) -> LedgerEvent:
        self._sequence += 1
        event = LedgerEvent(
            sequence=self._sequence,
            event_type=event_type,
            candidate_id=candidate_id,
            assessment_id=assessment_id,
            payload=payload,
            trace_id=trace_id,
        )
        self._event_log.append(event)
        return event

    def _validate_contribution(self, event: AbilityContributionEvent) -> None:
        if not 1 <= event.atom_id <= 1024:
            raise ValueError("atom_id must be in [1, 1024]")
        if not 0 <= event.normalized_score <= 1:
            raise ValueError("normalized_score must be in [0, 1]")
        if not 0 <= event.weight <= 1:
            raise ValueError("weight must be in [0, 1]")
