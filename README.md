# 归心 L9 Agent Runtime 与 B 端混合检索沙盒

这是归心 L9 核心研发团队 180 分钟沙盒考核的工程化交付。仓库目标不是传统 CRUD，而是展示 AI Infra / Agent Runtime / Capability Vector / Hybrid Retrieval 的系统设计与可运行原型能力。

## 核心目标

本项目完成从「静态题库」到「AI 动态出题 + 原子能力资产落盘 + B 端混合检索」的闭环：

```text
Candidate_DNA
-> Dynamic Battlefield
-> X-RAG Adversarial Probe
-> Oracle Judge
-> Contribution Ledger
-> 32/128/1024 Capability Vectors
-> Hybrid Retrieval
-> RRF Fusion
-> Mock Cross-Encoder Rerank
```

## 硬性约束

- 不引入 Elasticsearch、Milvus、Pinecone、Weaviate、RedisSearch 或任何外部搜索引擎。
- 底座面向 Supabase PostgreSQL + pgvector。
- 所有数据库、RPC、模型调用均使用 Mock。
- RRF 手写实现，不依赖第三方排序库。
- `search_pipeline.py` 可本地运行。

## 仓库结构

```text
guixin-l9-runtime/
├── prompts/        # 四个 Agent System Prompt
├── runtime/        # FSM、Circuit Breaker、Execution Policy、Orchestrator
├── evaluation/     # Contribution Ledger、Judge Engine、Capability Projection
├── events/         # Assessment Event 与 Replay Engine
├── vectors/        # Candidate Vector Writer、HNSW Index、Time Decay
├── retrieval/      # L1/L2/L3 Recall、RRF、Rerank、FastAPI Pipeline
├── mocks/          # Mock RPC、Mock pgvector、Mock reranker
├── observability/  # Trace、Metrics、Audit Logger
├── schemas/        # Candidate DNA / Judge Result / Report JSON Schema
├── sql/            # Supabase PostgreSQL DDL 与迁移
├── docs/           # 架构、状态机、检索链路说明
└── tests/          # 轻量验证测试
```

## 如何运行

安装依赖：

```bash
pip install -r requirements.txt
```

直接运行检索管线：

```bash
python -m retrieval.search_pipeline
```

启动 FastAPI：

```bash
uvicorn retrieval.search_pipeline:app --reload --port 8000
```

调用接口：

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"需要一个能在高并发下处理 Redis 分布式死锁的后端，不限语言","top_k":3}'
```

## 如何测试

```bash
pytest tests -q
```

覆盖点：

- RRF 排名与融合公式。
- 状态机枚举与关键状态存在性。
- FastAPI search pipeline 返回 Top Candidates。

## 什么是 Mock

- `mocks/mock_rpc.py`：模拟 Supabase RPC。
- `mocks/mock_pgvector.py`：模拟 pgvector cosine/HNSW 召回。
- `mocks/mock_reranker.py`：模拟 BGE/Cross-Encoder reranker。

真实生产环境只需要替换这些边界，不需要改 RRF 和 pipeline 的核心流程。

## 为什么匹配归心 L9 要求

1. **Agent Prompt**：四个 Agent 均采用 schema-first、JSON-only、禁止幻觉、证据绑定和 deterministic scoring 约束。
2. **Runtime Engineering**：包含 FSM、Circuit Breaker、RuntimeExecutionPolicy、Trace ID 和 timeout budget。
3. **Evaluation Ledger**：通过 `CapabilityContributionLedger` 保存 question-level contribution，避免直接覆盖最终向量。
4. **Capability Projection**：通过 `CapabilityProjector` 投影 1024 原子能力向量，并 rollup 到 128/32。
5. **Hybrid Retrieval**：实现 L1 32D、L2 128D、L3 1024D、Sparse Recall、RRF、Mock Rerank。
6. **PostgreSQL DDL**：`sql/v2_schema.sql` 包含 pgvector HNSW、JSONB GIN、contribution ledger、event replay、candidate_vectors 三层向量。

## 评审入口

- `docs/acceptance_matrix.md`：验收项映射。
- `docs/architecture.md`：整体架构图。
- `docs/state_machine.md`：状态机与失败处理。
- `docs/retrieval_flow.md`：检索链路。
- `retrieval/search_pipeline.py`：可运行主入口。
