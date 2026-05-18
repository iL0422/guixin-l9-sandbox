from __future__ import annotations

import uuid


def new_trace_id(prefix: str = "gx-l9") -> str:
    return f"{prefix}-{uuid.uuid4()}"
