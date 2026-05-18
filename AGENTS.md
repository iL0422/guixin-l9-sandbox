# AGENTS.md

## 项目背景

本仓库是归心 L9 Runtime 的限时工程考核交付，目标是展示 AI Infra 风格的候选人评估系统与 B 端混合检索平台能力。

这不是生产级 SaaS 系统，也不是普通 CRUD demo。考核重点是架构判断、Agent Runtime 编排、结构化评价、能力向量持久化、Hybrid Retrieval 管线设计。

## 技术栈约束

- 语言：Python 3.11+
- API 框架：FastAPI
- 数据库目标：Supabase PostgreSQL
- 向量数据库目标：pgvector
- 禁止引入 Elasticsearch、Milvus、Pinecone、Weaviate、RedisSearch 或任何外部搜索引擎。
- 所有数据库、RPC、模型调用必须在 Python 中 Mock。
- 代码必须能在本地运行，不依赖真实 Supabase 凭证。
- 合适位置使用 Pydantic 表达数据契约。
- PostgreSQL DDL 和迁移设计使用纯 SQL 文件。

## 核心业务概念

系统由四个核心 Agent 驱动：

1. Ingestion Agent
   - 解析非结构化简历和候选人自选子能力。
   - 输出结构化 Candidate_DNA JSON。
   - 禁止生成没有证据支撑的技能。

2. Battlefield Agent
   - 生成动态私有面试题或沙盒任务。
   - 使用 candidate DNA、role schema 和选定原子能力。
   - 输出题目及其关联原子能力权重。

3. X-RAG Agent
   - 观察运行时代码 Diff 或回答轨迹。
   - 在逻辑脆弱点注入对抗追问。
   - 必须使用 debounce、checkpoint 和 circuit breaker。

4. Oracle Judge Agent
   - 输出 deterministic JSON evaluation。
   - 写入 1024 维 capability vector。
   - 只评分 role schema 中预定义的 ability atoms。
   - 禁止输出自由发挥的库外能力。

## 必须体现的架构主题

仓库必须强表达 AI Infra / Runtime Engineering，而不是 LangChain demo。

必须覆盖：

- Runtime orchestration
- Finite state machine
- Circuit breaker
- Structured JSON output
- Contribution ledger
- Replayable assessment events
- Capability projection
- 32 / 128 / 1024 hierarchical vectors
- pgvector HNSW index design
- JSONB + GIN sparse metadata search
- Hybrid retrieval
- RRF fusion
- Cross-encoder rerank mock
- Trace ID and audit logging
- Token budget and runtime timeout policy

## 必须具备的仓库结构

```text
guixin-l9-runtime/
├── README.md
├── AGENTS.md
├── prompts/
│   ├── ingestion_agent.md
│   ├── battlefield_agent.md
│   ├── xrag_agent.md
│   └── oracle_judge.md
├── runtime/
│   ├── orchestrator.py
│   ├── state_machine.py
│   ├── breaker.py
│   ├── runtime_context.py
│   └── execution_policy.py
├── retrieval/
│   ├── search_pipeline.py
│   ├── recall.py
│   ├── fusion.py
│   ├── rerank.py
│   └── vector_router.py
├── evaluation/
│   ├── judge_engine.py
│   ├── score_normalizer.py
│   ├── contribution_ledger.py
│   └── capability_projection.py
├── events/
│   ├── event_models.py
│   ├── assessment_events.py
│   └── replay_engine.py
├── vectors/
│   ├── embedding_writer.py
│   ├── hnsw_index_manager.py
│   └── vector_decay.py
├── schemas/
│   ├── report_schema.json
│   ├── candidate_dna_schema.json
│   └── judge_result_schema.json
├── sql/
│   ├── v2_schema.sql
│   └── migration.sql
├── observability/
│   ├── tracing.py
│   ├── metrics.py
│   └── audit_logger.py
├── mocks/
│   ├── mock_rpc.py
│   ├── mock_pgvector.py
│   └── mock_reranker.py
├── docs/
│   ├── architecture.md
│   ├── state_machine.md
│   └── retrieval_flow.md
└── tests/
    ├── test_rrf.py
    ├── test_state_machine.py
    └── test_search_pipeline.py
```

## 实现要求

1. Prompt 文件
   - 必须是严格的 System Prompt。
   - 必须包含 JSON-only 输出约束。
   - 必须包含 hallucination rejection 规则。
   - 必须包含 schema validation 规则。
   - 必须体现高压面试官行为。
   - 不允许出现泛泛的 “you are helpful” 表述。

2. Runtime
   - 实现有限状态机：
     `CREATED -> INGESTING -> DNA_VALIDATED -> BATTLEFIELD_GENERATED -> COMBAT_ACTIVE -> XRAG_OBSERVING -> EVALUATING -> VECTOR_PERSISTING -> CERTIFIED`
   - 同时包含 `FAILED`、`FUSED`、`DEGRADED` 状态。
   - 实现 retry budget、timeout budget 和 circuit breaker。
   - Orchestrator 需要体现 4 个 Agent 如何串联。

3. Evaluation
   - 实现 contribution ledger 数据模型。
   - 实现 mock scoring aggregation：
     `question ability scores -> assessment ability aggregate -> candidate ability snapshot -> 1024 vector`
   - 不允许在没有保留 contribution events 的情况下直接覆盖最终向量。

4. Retrieval
   - `search_pipeline.py` 必须可运行。
   - 实现 L1/L2/L3 hierarchical recall：
     - L1：32-dimensional coarse vector recall
     - L2：128-dimensional mid-level vector recall
     - L3：1024-dimensional fine vector recall + sparse skill recall
   - 手写实现 RRF。
   - RRF 公式：`score += weight / (k + rank)`
   - RRF 阶段禁止调用任何 LLM。
   - 使用 mock candidate data。
   - 最终输出 Top Candidates JSON。

5. SQL
   - 使用 PostgreSQL / Supabase 兼容语法。
   - 包含 `CREATE EXTENSION IF NOT EXISTS vector;`
   - 包含 ability taxonomy tables。
   - 包含 candidate vectors table，字段为 `vector(32)`、`vector(128)`、`vector(1024)`。
   - 包含 HNSW indexes。
   - 包含 JSONB 字段和 GIN indexes。
   - 包含 assessment event / contribution ledger tables。
   - 包含从 legacy `candidates.skill_vector`、`assessment_embedding`、`resume_embedding` 平滑迁移到新 `candidate_vectors` 的设计。

6. Docs
   - README 必须解释：
     - 项目目标
     - 架构
     - 如何运行
     - 哪些内容是 Mock
     - 为什么设计匹配归心 L9 要求
   - `docs/architecture.md` 必须包含 Mermaid 图。
   - `docs/retrieval_flow.md` 必须解释 L1/L2/L3 + Sparse Sidecar + RRF + Rerank。
   - `docs/state_machine.md` 必须解释生命周期和失败处理。

## 质量要求

优先保证工程清晰度，而不是堆功能。

最终仓库应看起来像 AI Infra prototype，而不是 CRUD demo。

推荐使用专业命名：

- CapabilityContributionLedger
- AssessmentReplayEngine
- RuntimeExecutionPolicy
- HierarchicalVectorRouter
- RRFMerger
- OracleJudgeEngine
- CapabilityProjector

避免玩具命名：

- test.py
- demo.py
- search2.py
- 无明确职责的 utils.py

## 验证方式

实现后运行：

```bash
python -m retrieval.search_pipeline
pytest
```

如果 pytest 环境较重，至少提供轻量测试覆盖：

- RRF ranking
- state transition validity
- search pipeline returns top candidates
