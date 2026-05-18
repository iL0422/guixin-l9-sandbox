# 旧表架构审查

本审查基于附件中的 51 张脱敏 DDL。结论不是“在旧表上补几个字段”，而是需要把 L9 动态出题和 B 端检索从结果态模型升级为可追溯的事件账本模型。

## 系统性问题

### 1. `candidates` 热表过载

旧表把身份信息、隐私字段、筛选字段、积分字段、多个 embedding、池子归属和搜索资产都塞进 `candidates`。在高并发搜索和频繁评分更新下，这会导致：

- 行宽过大，缓存命中率下降。
- 画像更新和基础资料更新互相干扰。
- HNSW 索引维护成本放大。
- 隐私字段与检索字段混表，权限边界不清。

### 2. 向量语义不稳定

旧表存在 `skill_vector`、`assessment_embedding`、`resume_embedding` 等字段，但没有强制维度和业务含义。对 L9 方案来说，1024 维每一维必须稳定对应 `ability_library.atom_id`，否则 B 端检索无法解释，也无法长期演进。

### 3. JSONB 太多但缺少契约

`subskill_ratings`、`question_evaluations`、`final_report_structured`、`skills_assessed` 等字段大量使用 JSONB，但没有 schema 约束。问题是：

- 无法稳定回放。
- 难以做迁移和灰度。
- 难以解释“某个能力分为什么是这个值”。
- 容易出现同一语义多种写法。

### 4. 动态题目缺少实例账本

旧表仍以 `question_bank` 为中心，但 L9 的核心是动态出题。动态题必须有稳定的 `assessment_question_instances`，并显式记录：

- 这道题命中了哪些原子能力。
- 每个原子能力权重是多少。
- 候选人的证据是什么。
- 评分来源是 AI、规则还是人工覆写。

### 5. 重做和回放机制缺失

如果候选人重做某次 assessment，旧聚合表容易重复累计或直接覆盖。正确做法是保留 contribution version，通过 `is_active` 切换有效贡献，再重算候选人快照和向量。

### 6. RRF 阶段有潜在 OOM 风险

如果双轨召回直接返回全量 profile_data 或 reranker_payload，后端会在 Top-N 前承受大量无效网络和内存压力。RRF 阶段应该只处理：

```text
candidate_id
rank
score
source
```

只有 RRF 得出 Top 50 后，才读取 `reranker_payload` 进入 Cross-Encoder。

### 7. 1024 维不适合直接全库粗搜

1024 维能力向量有解释价值，但高维稀疏向量直接全库粗召回容易受维度诅咒影响。更稳妥的路径是：

```text
32 维粗召回 -> 128 维中召回 -> 1024 维精召回 -> Sparse Recall 补漏 -> RRF -> Rerank
```

## 重构原则

1. 分数和向量分离：分数负责解释，向量负责召回。
2. 事实和快照分离：候选人当前画像必须能由底层事件重算。
3. 题目和能力显式绑定：禁止动态字符串成为能力匹配标准。
4. 粗召回和精排分层：避免在早期阶段拉取大字段。
5. 新旧表平滑迁移：先双写，再回填，再灰度切换读路径。

对应 DDL 见 `sql/v2_schema.sql`。
