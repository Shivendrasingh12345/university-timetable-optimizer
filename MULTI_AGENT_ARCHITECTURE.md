# Multi-Agent Architecture — UniOptima AI (Phase 4)

## Orchestration Workflow (`backend/app/ai/multi_agent.py`)
`User Request → Security Guardrail → Intent Classification (SupervisorAgent) → RBAC Tool Allowlist → Specialized Agent Execution → Deterministic Validation → Explanation → Final Response`

## Specialized Agents (10)
1. **SupervisorAgent**: Classifies intent, enforces guardrails, manages execution trace and max-step budget (`max_steps=6`).
2. **SchedulingAgent**: Recommends optimization algorithms and invokes scheduling services.
3. **ConflictDetectionAgent**: Runs deterministic structured conflict detection.
4. **ResourceAllocationAgent**: Fast-path direct DB schedule & resource retrieval.
5. **AnalyticsAgent**: Workload and utilization diagnostics.
6. **PredictionAgent**: Quality & configuration guidance.
7. **SimulationAgent**: Isolated What-If scenario execution (admin-only).
8. **KnowledgeRetrievalAgent**: Authorized policy document RAG with source citations.
9. **ValidationAgent**: RBAC & hard-constraint verification.
10. **ExplanationAgent**: Evidence-backed human-readable explanations.

## Security & Guardrails
- Blocks prompt-injection & SQL-injection patterns (`400 Bad Request`).
- Enforces per-role agent allowlists (`admin`, `faculty`, `student`; unauthorized agent access returns `403 Forbidden`).
- Logs every run to `agent_execution_runs` with `intent`, `agents_invoked`, `blocked`, and `execution_time_ms`.
