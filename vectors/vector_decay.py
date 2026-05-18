from __future__ import annotations

import math


def apply_time_decay(score: float, months_since_certified: float, decay_lambda: float = 0.03) -> float:
    return score * math.exp(-decay_lambda * max(0.0, months_since_certified))
