-- Smooth migration plan from legacy profile/vector fields to L9 runtime tables.

begin;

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
on conflict (candidate_id) do update
set profile_data = excluded.profile_data,
    updated_at = now();

insert into public.candidate_vectors (candidate_id, ability_vec_1024, vec_version, updated_at)
select
  c.id,
  c.skill_vector::extensions.vector(1024),
  'legacy-skill-vector-backfill',
  now()
from public.candidates c
where c.skill_vector is not null
on conflict (candidate_id) do nothing;

update public.candidates
set l9_profile_migrated_at = now()
where l9_profile_migrated_at is null;

commit;
