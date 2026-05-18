-- 归心 L9 重构 DDL，目标环境为 Supabase PostgreSQL 15+。
-- 核心目标：动态评估事件账本 + pgvector 混合检索。

create extension if not exists vector with schema extensions;
create extension if not exists pgcrypto;

-- ============================================================
-- 1. 旧 DDL 架构审查摘要
-- ============================================================
-- 主要系统性缺陷：
-- 1) candidates 热表过载：身份、隐私、筛选、积分、embedding 和检索资产混在一张表中。
--    高并发下会导致行膨胀、更新噪声和缓存命中率下降。
-- 2) 向量语义不清：skill_vector、assessment_embedding、resume_embedding 缺少固定维度与来源。
--    即使存在 HNSW 索引，也无法保证每一维的业务含义稳定。
-- 3) JSONB 缺少契约：评分、报告、技能等 JSONB 字段难以 replay、迁移和审计。
-- 4) 静态题库依赖过强：动态生成题需要 question instance 和 ability binding。
-- 5) 检索弹药混杂：RRF 阶段应只移动 ID 和 rank，reranker_payload 应在 fusion 后再读取。
-- 6) 缺少事件账本：现有聚合无法解释候选人能力分来源，重做 assessment 容易重复累计。
-- 7) 索引与日志模型不匹配：重复索引和未分区追加日志会放大写入成本。

-- ============================================================
-- 2. 原子能力底座
-- ============================================================
create table if not exists public.ability_library (
  atom_id smallint primary key check (atom_id between 1 and 1024),
  atom_code text generated always as ('A' || lpad(atom_id::text, 4, '0')) stored,
  name text not null unique,
  domain text not null,
  description text,
  status text not null default 'active' check (status in ('active', 'deprecated')),
  created_at timestamptz not null default now()
);

create table if not exists public.ability_taxonomy_nodes (
  id uuid primary key default gen_random_uuid(),
  ability_code text not null unique,
  ability_name text not null,
  layer smallint not null check (layer in (32, 128, 1024)),
  atom_id smallint references public.ability_library(atom_id),
  vector_index int not null,
  status text not null default 'active' check (status in ('active', 'deprecated')),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (layer, vector_index)
);

create table if not exists public.ability_taxonomy_edges (
  parent_id uuid not null references public.ability_taxonomy_nodes(id) on delete cascade,
  child_id uuid not null references public.ability_taxonomy_nodes(id) on delete cascade,
  weight numeric(8, 6) not null check (weight >= 0 and weight <= 1),
  rollup_mode text not null default 'weighted_mean' check (rollup_mode in ('weighted_mean', 'max', 'ema')),
  primary key (parent_id, child_id),
  check (parent_id <> child_id)
);

create table if not exists public.role_schemas (
  id uuid primary key default gen_random_uuid(),
  role_code text not null unique,
  role_name text not null,
  version int not null default 1,
  dimensions jsonb not null,
  blueprint_prompt text not null,
  status text not null default 'active' check (status in ('draft', 'active', 'archived')),
  created_at timestamptz not null default now(),
  constraint role_schema_dimensions_is_array check (jsonb_typeof(dimensions) = 'array')
);

create index if not exists idx_role_schemas_dimensions_gin
  on public.role_schemas using gin (dimensions jsonb_path_ops);

-- ============================================================
-- 3. 候选人检索资产
-- ============================================================
create table if not exists public.candidate_profiles_l9 (
  candidate_id uuid primary key references public.candidates(id) on delete cascade,
  profile_data jsonb not null default '{"verified_skills":[],"reranker_payload":""}'::jsonb,
  latest_assessment_id uuid references public.assessments(id) on delete set null,
  last_certified_at timestamptz,
  updated_at timestamptz not null default now(),
  constraint profile_verified_skills_array check (jsonb_typeof(profile_data->'verified_skills') = 'array'),
  constraint profile_payload_string check (jsonb_typeof(profile_data->'reranker_payload') = 'string')
);

create index if not exists idx_candidate_profiles_l9_gin
  on public.candidate_profiles_l9 using gin (profile_data jsonb_path_ops);

create table if not exists public.candidate_vectors (
  candidate_id uuid primary key references public.candidates(id) on delete cascade,
  ability_vec_32 extensions.vector(32),
  ability_vec_128 extensions.vector(128),
  ability_vec_1024 extensions.vector(1024),
  vec_version text not null,
  updated_at timestamptz not null default now()
);

create index if not exists idx_candidate_vectors_32_hnsw
  on public.candidate_vectors using hnsw (ability_vec_32 extensions.vector_cosine_ops)
  with (m = 16, ef_construction = 64);

create index if not exists idx_candidate_vectors_128_hnsw
  on public.candidate_vectors using hnsw (ability_vec_128 extensions.vector_cosine_ops)
  with (m = 16, ef_construction = 80);

create index if not exists idx_candidate_vectors_1024_hnsw
  on public.candidate_vectors using hnsw (ability_vec_1024 extensions.vector_cosine_ops)
  with (m = 32, ef_construction = 128);

-- ============================================================
-- 4. 动态评估证据账本
-- ============================================================
create table if not exists public.assessment_question_instances (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  source_question_bank_id uuid references public.question_bank(id) on delete set null,
  question_type text not null check (question_type in ('code', 'architecture', 'product', 'follow_up')),
  round_no int not null check (round_no > 0),
  difficulty_level numeric(4, 2) not null check (difficulty_level >= 0 and difficulty_level <= 10),
  generation_prompt_version text not null,
  question_payload jsonb not null,
  status text not null default 'active' check (status in ('active', 'voided', 'replaced')),
  created_at timestamptz not null default now()
);

create index if not exists idx_question_instances_assessment
  on public.assessment_question_instances (assessment_id, round_no);

create table if not exists public.question_ability_bindings (
  question_instance_id uuid not null references public.assessment_question_instances(id) on delete cascade,
  ability_node_id uuid not null references public.ability_taxonomy_nodes(id),
  atom_id smallint not null references public.ability_library(atom_id),
  layer smallint not null default 1024 check (layer = 1024),
  weight numeric(8, 6) not null check (weight > 0 and weight <= 1),
  binding_source text not null check (binding_source in ('llm_generated', 'rule_mapped', 'human_reviewed')),
  confidence numeric(8, 6) not null check (confidence >= 0 and confidence <= 1),
  primary key (question_instance_id, ability_node_id)
);

create index if not exists idx_question_ability_bindings_atom
  on public.question_ability_bindings (atom_id);

create table if not exists public.question_ability_scores (
  id uuid primary key default gen_random_uuid(),
  question_instance_id uuid not null references public.assessment_question_instances(id) on delete cascade,
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  ability_node_id uuid not null references public.ability_taxonomy_nodes(id),
  atom_id smallint not null references public.ability_library(atom_id),
  raw_score numeric(5, 2) not null check (raw_score >= 0 and raw_score <= 100),
  normalized_score numeric(8, 6) not null check (normalized_score >= 0 and normalized_score <= 1),
  weight numeric(8, 6) not null check (weight >= 0 and weight <= 1),
  contribution_score numeric(8, 6) generated always as (normalized_score * weight) stored,
  score_source text not null check (score_source in ('ai_grader', 'objective_rule', 'human_override')),
  grader_version text not null,
  evidence jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_question_ability_scores_assessment
  on public.question_ability_scores (assessment_id, atom_id);

create index if not exists idx_question_ability_scores_candidate
  on public.question_ability_scores (candidate_id, atom_id);

create table if not exists public.assessment_events_l9 (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  event_type text not null,
  trace_id text not null,
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  constraint assessment_events_payload_object check (jsonb_typeof(payload) = 'object')
);

create index if not exists idx_assessment_events_l9_assessment
  on public.assessment_events_l9 (assessment_id, created_at);

create index if not exists idx_assessment_events_l9_trace
  on public.assessment_events_l9 (trace_id);

create index if not exists idx_assessment_events_l9_payload_gin
  on public.assessment_events_l9 using gin (payload jsonb_path_ops);

create table if not exists public.assessment_replay_checkpoints_l9 (
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  checkpoint_version int not null,
  replay_state jsonb not null default '{}'::jsonb,
  vector_version text,
  created_at timestamptz not null default now(),
  primary key (assessment_id, checkpoint_version),
  constraint replay_state_object check (jsonb_typeof(replay_state) = 'object')
);

create table if not exists public.assessment_ability_aggregates (
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  ability_node_id uuid not null references public.ability_taxonomy_nodes(id),
  atom_id smallint references public.ability_library(atom_id),
  layer smallint not null check (layer in (32, 128, 1024)),
  aggregation_mode text not null default 'weighted_mean',
  score numeric(8, 6) not null check (score >= 0 and score <= 1),
  support_count int not null default 0 check (support_count >= 0),
  support_weight numeric(10, 6) not null default 0,
  source_question_count int not null default 0,
  recomputed_at timestamptz not null default now(),
  primary key (assessment_id, ability_node_id)
);

create index if not exists idx_assessment_ability_aggregates_candidate
  on public.assessment_ability_aggregates (candidate_id, layer);

create table if not exists public.candidate_ability_contributions (
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  assessment_id uuid not null references public.assessments(id) on delete cascade,
  ability_node_id uuid not null references public.ability_taxonomy_nodes(id),
  layer smallint not null check (layer in (32, 128, 1024)),
  score numeric(8, 6) not null check (score >= 0 and score <= 1),
  weight numeric(10, 6) not null default 1,
  version int not null default 1,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  primary key (candidate_id, assessment_id, ability_node_id, version)
);

create index if not exists idx_candidate_contributions_active
  on public.candidate_ability_contributions (candidate_id, layer, is_active)
  where is_active = true;

create index if not exists idx_candidate_contributions_replay
  on public.candidate_ability_contributions (candidate_id, assessment_id, version, created_at desc);

create table if not exists public.candidate_ability_snapshots (
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  ability_node_id uuid not null references public.ability_taxonomy_nodes(id),
  layer smallint not null check (layer in (32, 128, 1024)),
  score numeric(8, 6) not null check (score >= 0 and score <= 1),
  aggregation_mode text not null default 'mean_of_assessments',
  assessment_count int not null default 0,
  last_assessment_id uuid references public.assessments(id) on delete set null,
  updated_at timestamptz not null default now(),
  primary key (candidate_id, ability_node_id)
);

-- ============================================================
-- 5. B-side Search Profiles and Sessions
-- ============================================================
create table if not exists public.job_requirement_profiles (
  id uuid primary key default gen_random_uuid(),
  job_id uuid references public.employer_jobs(id) on delete set null,
  query_text text not null,
  query_text_clean text not null,
  target_vec_32 extensions.vector(32),
  target_vec_128 extensions.vector(128),
  target_vec_1024 extensions.vector(1024),
  ability_weights jsonb not null default '{}'::jsonb,
  must_have_abilities jsonb not null default '[]'::jsonb,
  nice_to_have_abilities jsonb not null default '[]'::jsonb,
  llm_parse_payload jsonb not null default '{}'::jsonb,
  created_by uuid references public.users(id) on delete set null,
  created_at timestamptz not null default now(),
  constraint must_have_is_array check (jsonb_typeof(must_have_abilities) = 'array')
);

create index if not exists idx_job_requirement_profiles_gin
  on public.job_requirement_profiles using gin (ability_weights jsonb_path_ops);

create table if not exists public.search_sessions (
  id uuid primary key default gen_random_uuid(),
  requirement_profile_id uuid not null references public.job_requirement_profiles(id) on delete cascade,
  filters jsonb not null default '{}'::jsonb,
  mode text not null default 'hybrid_l9',
  recall_plan jsonb not null default '{}'::jsonb,
  rerank_model text,
  created_by uuid references public.users(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.search_candidate_scores (
  search_session_id uuid not null references public.search_sessions(id) on delete cascade,
  candidate_id uuid not null references public.candidates(id) on delete cascade,
  score_32 numeric(8, 6),
  score_128 numeric(8, 6),
  score_1024 numeric(8, 6),
  score_sparse numeric(8, 6),
  score_rerank numeric(8, 6),
  final_score numeric(8, 6),
  explanations jsonb not null default '{}'::jsonb,
  primary key (search_session_id, candidate_id)
);

create index if not exists idx_search_candidate_scores_final
  on public.search_candidate_scores (search_session_id, final_score desc);

create index if not exists idx_search_candidate_scores_candidate
  on public.search_candidate_scores (candidate_id);

-- ============================================================
-- 6. Smooth Migration Notes
-- ============================================================
-- 阶段 1：先创建新表，旧读路径保持不变。
-- 阶段 2：评分链路双写旧表和新 contribution ledger。
-- 阶段 3：回填历史 assessment 到 candidate_ability_contributions。
-- 阶段 4：从 candidate_ability_snapshots 发布 candidate_vectors。
-- 阶段 5：灰度上线分层检索，对比新旧 search session。
-- 阶段 6：将旧 candidates.skill_vector 和 assessment_embedding 标记为只读兼容字段。

-- 兼容性迁移示例：
alter table public.candidates
  add column if not exists l9_profile_migrated_at timestamptz;

insert into public.candidate_profiles_l9 (candidate_id, profile_data, updated_at)
select
  c.id,
  jsonb_build_object(
    'verified_skills', coalesce(c.skills_assessed, '[]'::jsonb),
    'reranker_payload', coalesce(c.final_report_structured->>'summary', '')
  ),
  now()
from public.candidates c
on conflict (candidate_id) do nothing;
