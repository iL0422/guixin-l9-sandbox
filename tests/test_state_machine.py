from runtime.state_machine import State


def test_required_runtime_states_exist():
    required = {
        "CREATED",
        "INGESTING",
        "DNA_VALIDATED",
        "BATTLEFIELD_GENERATED",
        "COMBAT_ACTIVE",
        "XRAG_OBSERVING",
        "EVALUATING",
        "VECTOR_PERSISTING",
        "CERTIFIED",
        "FAILED",
        "FUSED",
        "DEGRADED",
    }

    assert required.issubset({state.value for state in State})
