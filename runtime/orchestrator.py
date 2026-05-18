from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Awaitable, Callable

from runtime.execution_policy import RuntimeExecutionPolicy
from runtime.runtime_context import RuntimeContext
from runtime.state_machine import L9Session, State


JsonObject = dict[str, Any]
AsyncAgentCall = Callable[[JsonObject], Awaitable[JsonObject]]


@dataclass(frozen=True)
class AgentContract:
    name: str
    input_schema: str
    output_schema: str
    timeout_seconds: int
    max_retries: int
    fallback_reason: str


@dataclass(frozen=True)
class AgentEnvelope:
    trace_id: str
    contract: AgentContract
    payload: JsonObject
    token_budget_remaining: int


@dataclass
class TimeoutBudget:
    total_seconds: int
    started_at: float = field(default_factory=monotonic)

    def remaining(self) -> float:
        return max(0.0, self.total_seconds - (monotonic() - self.started_at))

    def assert_available(self, stage: str) -> None:
        if self.remaining() <= 0:
            raise TimeoutError(f"runtime budget exhausted before {stage}")


class L9AgentOrchestrator:
    """四 Agent 运行时 Harness。

    这里刻意写成偏基础设施的编排代码：沙盒没有真实模型 Key，
    但 trace 透传、输入输出契约、timeout budget、circuit breaker
    和 DEGRADED fallback flow 都保持生产可替换边界。
    """

    def __init__(self, policy: RuntimeExecutionPolicy | None = None) -> None:
        self.policy = policy or RuntimeExecutionPolicy()
        self.contracts = {
            "ingestion": AgentContract(
                name="Ingestion Agent",
                input_schema="schemas/candidate_dna_input_schema.json",
                output_schema="schemas/candidate_dna_schema.json",
                timeout_seconds=self.policy.ingestion_timeout_seconds,
                max_retries=self.policy.max_agent_retries,
                fallback_reason="ingestion_degraded_to_selected_subskills",
            ),
            "battlefield": AgentContract(
                name="Battlefield Agent",
                input_schema="schemas/candidate_dna_schema.json",
                output_schema="schemas/battlefield_schema.json",
                timeout_seconds=self.policy.battlefield_timeout_seconds,
                max_retries=self.policy.max_agent_retries,
                fallback_reason="battlefield_degraded_to_static_blueprint",
            ),
            "xrag": AgentContract(
                name="X-RAG Agent",
                input_schema="schemas/xrag_observation_schema.json",
                output_schema="schemas/xrag_probe_schema.json",
                timeout_seconds=self.policy.xrag_timeout_seconds,
                max_retries=1,
                fallback_reason="xrag_degraded_to_no_probe",
            ),
            "judge": AgentContract(
                name="Oracle Judge Agent",
                input_schema="schemas/battle_log_schema.json",
                output_schema="schemas/judge_result_schema.json",
                timeout_seconds=self.policy.judge_timeout_seconds,
                max_retries=self.policy.max_agent_retries,
                fallback_reason="judge_degraded_to_low_confidence_result",
            ),
        }

    async def run(
        self,
        session: L9Session,
        context: RuntimeContext,
        resume_text: str,
        selected_subskills: list[str],
        agents: dict[str, AsyncAgentCall],
    ) -> JsonObject:
        # 180 分钟沙盒总预算。每个 Agent 还有自己的局部 timeout。
        budget = TimeoutBudget(total_seconds=180 * 60)
        token_budget_remaining = context.token_budget

        # Task 1/2：Ingestion Agent 将简历和自选能力解析为 Candidate_DNA。
        session.state = State.INGESTING
        candidate_dna = await self._call_agent(
            session=session,
            context=context,
            contract=self.contracts["ingestion"],
            breaker=session.ingestion_breaker,
            budget=budget,
            agent_call=agents["ingestion"],
            payload={
                "resume_text": resume_text,
                "selected_subskills": selected_subskills,
                "role_schema_id": session.role_schema_id,
            },
            fallback=lambda: self._fallback_candidate_dna(selected_subskills),
            token_budget_remaining=token_budget_remaining,
        )
        session.state = State.DNA_VALIDATED

        # Task 1/2：Battlefield Agent 根据 DNA 和 role_schema 生成私有战役题。
        session.state = State.PROVISIONING
        battlefield = await self._call_agent(
            session=session,
            context=context,
            contract=self.contracts["battlefield"],
            breaker=session.battlefield_breaker,
            budget=budget,
            agent_call=agents["battlefield"],
            payload={"candidate_dna": candidate_dna, "role_schema_id": session.role_schema_id},
            fallback=lambda: self._fallback_battlefield(session.role_schema_id),
            token_budget_remaining=token_budget_remaining,
        )
        session.state = State.BATTLEFIELD_GENERATED

        # Task 2：进入 combat runtime，后续 X-RAG 只在 checkpoint 后观察，不按每次保存触发。
        session.state = State.COMBAT_ACTIVE
        session.evidence.append({
            "trace_id": context.trace_id,
            "event_type": "BATTLEFIELD_STARTED",
            "payload": battlefield,
        })

        # Task 1/2：X-RAG Agent 在逻辑薄弱点注入追问；失败时降级为 no_probe。
        session.state = State.XRAG_OBSERVING
        xrag_probe = await self._call_agent(
            session=session,
            context=context,
            contract=self.contracts["xrag"],
            breaker=session.xrag_breaker,
            budget=budget,
            agent_call=agents["xrag"],
            payload={"battlefield": battlefield, "evidence": session.evidence[-5:]},
            fallback=lambda: {"action": "no_probe", "audit_reason": "xrag_degraded_to_no_probe"},
            token_budget_remaining=token_budget_remaining,
        )
        if xrag_probe.get("action") == "circuit_break":
            session.state = State.DEGRADED

        # Task 1/3：Oracle Judge 输出 deterministic JSON 和 1024 维能力向量。
        session.state = State.EVALUATING
        judge_result = await self._call_agent(
            session=session,
            context=context,
            contract=self.contracts["judge"],
            breaker=session.judge_breaker,
            budget=budget,
            agent_call=agents["judge"],
            payload={
                "battlefield": battlefield,
                "battle_log": session.evidence,
                "xrag_probe": xrag_probe,
                "role_schema_id": session.role_schema_id,
            },
            fallback=lambda: self._fallback_judge_result(session.assessment_id),
            token_budget_remaining=token_budget_remaining,
        )

        # Task 3：向量持久化阶段，真实环境会写入 contribution ledger 与 candidate_vectors。
        session.state = State.VECTOR_PERSISTING
        session.state = State.CERTIFIED if judge_result.get("final_decision") == "certified" else State.FAILED
        return {
            "trace_id": context.trace_id,
            "state": session.state.value,
            "candidate_dna": candidate_dna,
            "battlefield": battlefield,
            "xrag_probe": xrag_probe,
            "judge_result": judge_result,
        }

    async def _call_agent(
        self,
        session: L9Session,
        context: RuntimeContext,
        contract: AgentContract,
        breaker,
        budget: TimeoutBudget,
        agent_call: AsyncAgentCall,
        payload: JsonObject,
        fallback: Callable[[], JsonObject],
        token_budget_remaining: int,
    ) -> JsonObject:
        # 所有 Agent 调用都包在统一 envelope 中，保证 trace_id、schema 和预算一致。
        budget.assert_available(contract.name)
        envelope = AgentEnvelope(
            trace_id=context.trace_id,
            contract=contract,
            payload=payload,
            token_budget_remaining=token_budget_remaining,
        )
        if not breaker.allow():
            # 熔断打开时不再调用模型，直接进入 DEGRADED fallback。
            session.state = State.DEGRADED
            return self._with_degraded_metadata(fallback(), contract, context.trace_id)

        try:
            result = await agent_call({
                "trace_id": envelope.trace_id,
                "input_schema": contract.input_schema,
                "output_schema": contract.output_schema,
                "payload": envelope.payload,
                "timeout_seconds": min(contract.timeout_seconds, int(budget.remaining())),
                "token_budget_remaining": envelope.token_budget_remaining,
            })
            breaker.success()
            return result
        except Exception:
            # 任一 Agent 异常都会被记录到 breaker，并返回带降级元信息的 fallback payload。
            breaker.fail()
            session.state = State.DEGRADED
            return self._with_degraded_metadata(fallback(), contract, context.trace_id)

    def _with_degraded_metadata(self, payload: JsonObject, contract: AgentContract, trace_id: str) -> JsonObject:
        return {
            **payload,
            "_degraded": True,
            "_trace_id": trace_id,
            "_fallback_reason": contract.fallback_reason,
            "_output_schema": contract.output_schema,
        }

    def _fallback_candidate_dna(self, selected_subskills: list[str]) -> JsonObject:
        return {
            "candidate_dna_version": "fallback-v1",
            "candidate_summary": {
                "primary_stack": selected_subskills,
                "seniority_hint": "unknown",
                "risk_flags": ["resume_parse_degraded"],
            },
            "atom_evidence": [],
        }

    def _fallback_battlefield(self, role_schema_id: str) -> JsonObject:
        return {
            "battlefield_version": "fallback-v1",
            "role_schema_id": role_schema_id,
            "mode": "code",
            "title": "Fallback Redis Lock Degradation Slice",
            "main_task": {
                "problem_statement": "修复一个包含 Redis 锁超时与幂等释放缺陷的服务切片。",
                "atom_weights": [{"atom_id": 145, "weight": 0.5}, {"atom_id": 502, "weight": 0.5}],
            },
        }

    def _fallback_judge_result(self, assessment_id: str) -> JsonObject:
        vector = [0.0] * 1024
        return {
            "judge_version": "fallback-v1",
            "assessment_id": assessment_id,
            "capability_vector": vector,
            "verified_skills": [],
            "reranker_payload": "评估链路降级，未产生可确权技能证据。",
            "final_decision": "invalid",
        }


async def run_l9_session(session: L9Session, resume_text: str, selected_subskills: list[str], agents: dict[str, AsyncAgentCall]):
    context = RuntimeContext(
        assessment_id=session.assessment_id,
        candidate_id=session.candidate_id,
        role_schema_id=session.role_schema_id,
    )
    return await L9AgentOrchestrator().run(session, context, resume_text, selected_subskills, agents)
