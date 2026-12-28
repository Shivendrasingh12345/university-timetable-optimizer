# UniOptima AI — Phase 4 Implementation Plan
## Advanced Artificial Intelligence, Multi-Agent Systems and Hybrid Optimization

**Branch:** `feature/phase-4-advanced-ai` (branched from `feature/phase-3-smart-scheduling`)

---

## 1. Verified Baseline (Phases 1–3)
- **Backend**: 28 relational tables across Alembic migrations `0001` & `0002`, JWT + Argon2id RBAC, Greedy + GA + ANN + Smart Rescheduler + Conflict Resolver, 23/23 passing pytest tests.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS SaaS application (`frontend-app/`), 4/4 passing Vitest tests, clean production build.

---

## 2. Phase 4 Architecture & Deliverables
1. **Google OR-Tools CP-SAT & Hybrid Engine (`backend/app/algorithms/cpsat_hybrid.py`)**:
   - Real `CpModel` / `CpSolver` with hard constraints (faculty/room/cohort no-overlap, capacity, lab match, weekly sessions, locked assignments), soft objectives, time limits, accurate statuses (`OPTIMAL`/`FEASIBLE`/`INFEASIBLE`/`UNKNOWN`), and independent validator verification.
   - Hybrid strategies: Greedy, GA, CP-SAT, Greedy+CP-SAT (solution hint), and Multi-Objective Pareto alternatives (Student-Friendly, Faculty-Friendly, Resource-Efficient, Balanced).
2. **Neuro-Symbolic AI, Explainable AI, What-If Simulator & GraphRAG (`backend/app/ai/neuro_symbolic.py`)**:
   - Symbolic rule engine (`RULE-LAB-001` .. `RULE-LUNCH-005`), evidence-backed XAI explanations, isolated What-If Simulator, authorized Knowledge GraphRAG with source citations, and adaptive algorithm recommender.
3. **Multi-Agent Orchestration (`backend/app/ai/multi_agent.py`)**:
   - 10 specialized agents (`Supervisor`, `Scheduling`, `ConflictDetection`, `ResourceAllocation`, `Analytics`, `Prediction`, `Simulation`, `KnowledgeRetrieval`, `Validation`, `Explanation`) with typed state, tool allowlists, max step limits, prompt-injection guardrails, and human-in-the-loop approval.
4. **Phase 4 DB Models, Migration `0003` & APIs (`/api/v1/ai/*`)**:
   - Persistent `knowledge_documents`, `simulation_scenarios`, `agent_execution_runs`, and `ai_usage_metrics`.
5. **Advanced AI Studio Frontend (`frontend-app/src/pages/AIStudioPage.tsx`)**:
   - Multi-Agent Console, CP-SAT/Hybrid Optimizer, What-If Simulator, Explainable AI Center, and Knowledge Base RAG.
