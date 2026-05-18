from __future__ import annotations

from events.event_models import AssessmentEvent


class AssessmentReplayEngine:
    def replay(self, events: list[AssessmentEvent]) -> dict:
        state = {"event_count": 0, "last_event_type": None, "evidence": []}
        for event in sorted(events, key=lambda item: item.created_at):
            state["event_count"] += 1
            state["last_event_type"] = event.event_type
            if event.event_type in {"DIFF_CAPTURED", "XRAG_ANSWERED", "TEST_LOG_CAPTURED"}:
                state["evidence"].append(event.payload)
        return state
