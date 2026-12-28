# Neuro-Symbolic AI, Explainable AI, What-If Simulator & Policy RAG — UniOptima AI (Phase 4)

## Module (`backend/app/ai/neuro_symbolic.py`)
- **Symbolic Rule Engine**: Evaluates explicit policy rules (`RULE-LAB-001`, `RULE-WORKLOAD-002`, `RULE-ROOM-003`, `RULE-LOCK-004`, `RULE-LUNCH-005`) so university policies always override unsupported AI suggestions.
- **Explainable AI (`explain_assignment_decision`)**: Produces evidence-backed explanations grounded in actual constraint evaluations and rule IDs.
- **Isolated What-If Simulator (`run_what_if_simulation`)**: Simulates `faculty_unavailable`, `rooms_closed`, `holiday_added`, and `enrollment_increase` without modifying published timetables; persists scenarios in `simulation_scenarios` and labels outputs with `is_hypothetical_estimate: true`.
- **Authorized Knowledge RAG (`retrieve_knowledge_chunks`)**: Searches university-scoped `knowledge_documents` and returns ranked excerpts with source citations.
- **Adaptive Algorithm Recommender (`recommend_optimization_algorithm`)**: Transparent rule-based recommendation selecting Greedy, CP-SAT, Greedy+CP-SAT, or Genetic Algorithm based on dataset size, locks, and runtime budget.
