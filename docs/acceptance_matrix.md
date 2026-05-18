# 验收覆盖矩阵

这份文档用于帮助评审者快速确认：题面要求是否逐项完成、对应文件在哪里、哪些地方体现了工程判断。

## 任务覆盖

| 任务 | 要求 | 对应文件 | 完成信号 |
| --- | --- | --- | --- |
| Task 1 | 四个核心 Agent System Prompt | `prompts/*.md` | Ingestion、Battlefield、X-RAG、Oracle Judge 均包含 JSON-only 输出约束、证据要求、反幻觉规则和失败降级策略。 |
| Task 2 | Agent 状态机与异常熔断 | `runtime/state_machine.py`、`runtime/breaker.py`、`runtime/execution_policy.py`、`runtime/orchestrator.py` | 覆盖 `CREATED -> INGESTING -> DNA_VALIDATED -> BATTLEFIELD_GENERATED -> COMBAT_ACTIVE -> XRAG_OBSERVING -> EVALUATING -> VECTOR_PERSISTING -> CERTIFIED`，并提供 timeout、fallback、circuit breaker。 |
| Task 2 | 前端极客认证报告 JSON Schema | `schemas/report_schema.json` | 包含六维雷达图、证据摘要、防伪 ID、payload hash、公开验证 URL。 |
| Task 2 | 1024 维能力输出 Schema | `schemas/capability_schema.json` | 强制 `capability_vector` 长度为 1024，能力 ID 限定在 1-1024，评分限定 0-1。 |
| Task 3 | 旧 51 表架构审查 | `sql/legacy_review.md` | 指出热表膨胀、向量语义不清、JSONB 无契约、动态题目缺少实例账本、RRF 阶段潜在 OOM 等问题。 |
| Task 3 | Supabase PostgreSQL 重构 DDL | `sql/v2_schema.sql` | 包含 `ability_library`、能力树、题目实例、能力绑定、评分账本、候选人快照、三层向量、HNSW/GIN 索引和平滑迁移路径。 |
| Task 4 | FastAPI 混合检索管线 | `retrieval/search_pipeline.py`、`retrieval/recall.py`、`retrieval/vector_router.py` | 提供 `/search` 与 `/health`，实现 L1 32 维、L2 128 维、L3 1024 维、Sparse Recall、RRF 融合和 Mock Rerank。 |
| Task 4 | 手写 RRF | `retrieval/rrf.py`、`retrieval/fusion.py`、`tests/test_rrf.py` | `weighted_rrf()` 使用倒数秩融合公式，不在融合阶段调用大模型，并有单元测试覆盖。 |
| 加分项 | Event Replay 与 Capability Projection | `events/`、`evaluation/`、`vectors/` | `AssessmentReplayEngine`、`CapabilityContributionLedger`、`CapabilityProjector`、`CandidateVectorWriter` 表达可回放评分资产。 |

## 代码品味体现

1. **边界清楚**：Query Parser、Recall、RRF、Reranker 被拆成可替换边界，Mock 不污染核心算法。
2. **模型克制**：RRF 阶段严格不调用 LLM，符合题面“绝对禁止在此步调用大模型”的要求。
3. **数据可追溯**：DDL 不直接覆盖候选人总分，而是引入 question-level ledger 和 contribution version，支持重做、回放、审计。
4. **检索分层**：32/128/1024 三层向量对应粗召回、中召回、精召回，避免直接用 1024 维做全库粗搜。
5. **性能意识**：RRF 只传递 ID 和 rank，Top-N 后再拉取 `reranker_payload`，降低网络与内存压力。
6. **可验证**：仓库包含 pytest 测试，评审者可以直接运行。

## 建议评审路径

1. 先读 `README.md` 了解仓库结构。
2. 看本文件确认四个 Task 的覆盖关系。
3. 看 `prompts/` 判断大模型约束能力。
4. 看 `sql/legacy_review.md` 与 `sql/v2_schema.sql` 判断架构重构能力。
5. 运行测试：

```bash
pip install -r requirements.txt
pytest tests -q
```

6. 启动接口：

```bash
uvicorn retrieval.search_pipeline:app --reload --port 8000
```

7. 调用搜索：

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"需要一个能在高并发下处理 Redis 分布式死锁的后端，不限语言","top_k":3}'
```

## 未接真实基础设施的部分

本沙盒不连接真实数据库和模型服务，因此以下部分以 Mock 边界表达：

- Query Parser Agent 的目标向量生成。
- Supabase RPC 的三层向量召回。
- PostgreSQL GIN/BM25 稀疏召回。
- BGE-Reranker 或其他 Cross-Encoder 服务。

这些边界已经在代码中单独隔离，后续替换真实服务时不需要改动 RRF 核心逻辑。
