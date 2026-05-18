# B 端混合检索链路

检索目标：在不引入 Elasticsearch 的前提下，用 PostgreSQL + pgvector 支撑 B 端候选人搜索。

## 链路

```mermaid
flowchart LR
    A["HR Query"] --> B["Query Parser / Vector Router"]
    B --> C["L1 32D Coarse Recall"]
    C --> D["L2 128D Mid Recall"]
    D --> E["L3 1024D Fine Recall"]
    B --> F["Sparse JSONB / BM25 Sidecar"]
    E --> G["RRFMerger"]
    F --> G
    G --> H["Top 50 IDs"]
    H --> I["Fetch reranker_payload"]
    I --> J["Mock Cross-Encoder Rerank"]
    J --> K["Top Candidates"]
```

## 分层召回

- L1：32 维宏观能力向量，负责粗召回。
- L2：128 维能力族向量，负责收窄。
- L3：1024 维原子能力向量，负责精召回。
- Sparse Recall：基于 `profile_data.verified_skills` 和 `reranker_payload` 做补漏。

## RRF

手写公式：

```text
score += weight / (k + rank)
```

本仓库实现位置：

```text
retrieval/rrf.py
retrieval/fusion.py
```

RRF 阶段不调用 LLM，不读取大字段，只融合 ID、rank、source 和 score。
