# Runtime 状态机

AGENTS.md 要求的状态机为：

```text
CREATED
-> INGESTING
-> DNA_VALIDATED
-> BATTLEFIELD_GENERATED
-> COMBAT_ACTIVE
-> XRAG_OBSERVING
-> EVALUATING
-> VECTOR_PERSISTING
-> CERTIFIED
```

并包含失败态：

```text
FAILED / FUSED / DEGRADED / CIRCUIT_OPEN / INVALID
```

## Mermaid

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> INGESTING
    INGESTING --> DNA_VALIDATED
    INGESTING --> DEGRADED: Ingestion timeout fallback
    DNA_VALIDATED --> BATTLEFIELD_GENERATED
    BATTLEFIELD_GENERATED --> COMBAT_ACTIVE
    COMBAT_ACTIVE --> XRAG_OBSERVING
    XRAG_OBSERVING --> COMBAT_ACTIVE: no_probe
    XRAG_OBSERVING --> CIRCUIT_OPEN: repeated probe failure
    COMBAT_ACTIVE --> EVALUATING
    EVALUATING --> VECTOR_PERSISTING
    VECTOR_PERSISTING --> CERTIFIED
    EVALUATING --> FAILED
    CIRCUIT_OPEN --> DEGRADED
```

## 熔断策略

- Ingestion timeout：12 秒，失败降级为 selected_subskills 的最小 DNA。
- Battlefield timeout：15 秒，失败降级为 fallback blueprint。
- X-RAG timeout：8 秒，失败返回 `no_probe`，避免打断候选人。
- Oracle Judge timeout：20 秒，失败返回低置信度 deterministic judge。
- X-RAG 触发需要 checkpoint + debounce，禁止每次保存都触发。
