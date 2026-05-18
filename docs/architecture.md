# 架构说明

本仓库是归心 L9 Runtime 的 AI Infra 原型。它不是普通 CRUD 骨架，而是围绕两条闭环展开：

- C 端战役闭环：候选人简历 -> 动态出题 -> X-RAG 对抗 -> Oracle Judge -> 能力资产落盘。
- B 端检索闭环：HR Query -> 分层向量召回 -> Sparse Sidecar -> RRF -> Mock Reranker -> Top Candidates。

## 全链路图

```mermaid
flowchart TD
    subgraph C["C 端战役闭环"]
        A["Resume + Selected Abilities"] --> B["Ingestion Agent<br/>Candidate_DNA JSON"]
        B --> C1["Battlefield Agent<br/>Private Scenario + Atom Weights"]
        C1 --> D["Combat Runtime<br/>Trace + Timeout Budget"]
        D --> E["X-RAG Agent<br/>Checkpoint Probe + Circuit Breaker"]
        E --> D
        D --> F["Oracle Judge Agent<br/>Deterministic JSON + 1024D Vector"]
        F --> G["CapabilityContributionLedger<br/>Event Sourcing"]
        G --> H["AssessmentReplayEngine"]
        G --> I["CapabilityProjector<br/>32 / 128 / 1024"]
        I --> J["candidate_vectors"]
        F --> K["profile_data<br/>verified_skills + reranker_payload"]
    end

    subgraph B2["B 端检索闭环"]
        L["HR Natural Language Query"] --> M["HierarchicalVectorRouter<br/>Tags + Target Vectors"]
        M --> N["L1 32D Coarse Recall"]
        N --> O["L2 128D Mid Recall"]
        O --> P["L3 1024D Fine Recall"]
        M --> Q["Sparse Sidecar<br/>JSONB GIN / BM25 Mock"]
        P --> R["RRFMerger<br/>weighted rank fusion"]
        Q --> R
        R --> S["Top 50 IDs"]
        S --> T["Fetch reranker_payload"]
        T --> U["Mock Cross-Encoder Rerank"]
        U --> V["Top Candidates + Score Breakdown"]
    end

    J --> N
    K --> Q
    K --> T
```

## C 端战役闭环

```mermaid
sequenceDiagram
    participant User as Candidate
    participant Ingestion as Ingestion Agent
    participant Battle as Battlefield Agent
    participant Runtime as L9 Runtime
    participant XRAG as X-RAG Agent
    participant Judge as Oracle Judge
    participant Ledger as Contribution Ledger
    participant Vector as Capability Projector

    User->>Ingestion: resume_text + selected_subskills
    Ingestion-->>Runtime: Candidate_DNA JSON
    Runtime->>Battle: DNA + role_schema
    Battle-->>Runtime: scenario + atom_weights
    Runtime->>XRAG: checkpoint evidence
    XRAG-->>Runtime: inject_probe or no_probe
    Runtime->>Judge: battle_log + role_schema
    Judge-->>Ledger: question ability scores
    Ledger-->>Vector: replay active contributions
    Vector-->>Runtime: 32/128/1024 vectors
```

## B 端检索闭环

```mermaid
sequenceDiagram
    participant HR as HR Query
    participant Router as HierarchicalVectorRouter
    participant Recall as HierarchicalRecallService
    participant Sparse as Sparse Sidecar
    participant RRF as RRFMerger
    participant Rerank as Mock Cross-Encoder

    HR->>Router: natural language query
    Router-->>Recall: target_vec_32/128/1024
    Recall-->>Recall: L1 32D coarse recall
    Recall-->>Recall: L2 128D mid recall
    Recall-->>Recall: L3 1024D fine recall
    Router-->>Sparse: extracted tags
    Sparse-->>RRF: sparse ranked hits
    Recall-->>RRF: dense ranked hits
    RRF-->>Rerank: Top 50 IDs + payload
    Rerank-->>HR: Top candidates + score breakdown
```

## 模块职责

- `prompts/`：四个 Agent 的强约束 System Prompt。
- `runtime/`：状态机、熔断器、执行预算、输入输出契约、降级 flow。
- `evaluation/`：评分归一化、事件溯源账本、能力投影、Oracle Judge Engine。
- `events/`：可回放 assessment event stream。
- `vectors/`：candidate vectors 写入、HNSW DDL 辅助、时间衰减。
- `retrieval/`：32/128/1024 分层召回、Sparse Sidecar、RRF、Mock Rerank。
- `mocks/`：Mock RPC、Mock pgvector、Mock reranker，保证本地无凭证运行。
- `sql/`：Supabase PostgreSQL + pgvector DDL 与迁移方案。

## 关键设计判断

1. 不把候选人能力直接写死在主表，而是从 contribution ledger replay 投影生成。
2. 1024 维向量不直接做全库粗搜，而是作为 L3 精召回。
3. RRF 阶段不调用任何模型，只做 weighted rank fusion。
4. Reranker 只接收 RRF Top-N 的 `reranker_payload`。
5. 所有真实数据库、模型和 RPC 都是可替换边界。
