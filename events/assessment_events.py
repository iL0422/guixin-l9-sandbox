from __future__ import annotations

import uuid

from events.event_models import AssessmentEvent


def make_assessment_event(assessment_id: str, candidate_id: str, event_type: str, payload: dict, trace_id: str) -> AssessmentEvent:
    return AssessmentEvent(
        event_id=str(uuid.uuid4()),
        assessment_id=assessment_id,
        candidate_id=candidate_id,
        event_type=event_type,
        payload=payload,
        trace_id=trace_id,
    )
