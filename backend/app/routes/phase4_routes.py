"""Phase 4 Advanced AI, Multi-Agent, CP-SAT, Hybrid Optimization, XAI, What-If & Knowledge RAG APIs (/api/v1/ai)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.ai.multi_agent import run_multi_agent_workflow
from backend.app.ai.neuro_symbolic import (
    evaluate_symbolic_rules,
    explain_assignment_decision,
    recommend_optimization_algorithm,
    retrieve_knowledge_chunks,
    run_what_if_simulation,
)
from backend.app.algorithms.cpsat_hybrid import generate_pareto_alternatives, solve_with_cpsat
from backend.app.database.session import get_db
from backend.app.models.db_models import (
    AgentExecutionRun,
    ClassroomRecord,
    FacultyRecord,
    KnowledgeDocument,
    SimulationScenario,
    TimetableRecord,
    User,
)
from backend.app.security.auth import (
    get_current_user,
    get_user_role_name,
    record_audit_log,
    require_roles,
)

router = APIRouter(prefix="/api/v1/ai", tags=["Phase 4 Advanced AI & Hybrid Optimization"])


def _tt_assignments(tt: TimetableRecord) -> List[Dict[str, Any]]:
    return [
        {
            "id": a.id,
            "course_code": a.course_code,
            "course_name": a.course_name,
            "faculty_code": a.faculty_code,
            "room_code": a.room_code,
            "cohort_code": a.cohort_code,
            "day": a.day,
            "start_time": a.start_time,
            "end_time": a.end_time,
            "is_locked": a.is_locked,
        }
        for a in tt.assignments
    ]


# ---------------------------------------------------------------------------
# 1. Multi-Agent AI Orchestration Console
# ---------------------------------------------------------------------------
class MultiAgentRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1200)
    timetable_id: Optional[int] = None


@router.post("/agents/chat")
def multi_agent_chat(
    payload: MultiAgentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = get_user_role_name(user, db)
    q = db.query(TimetableRecord).filter(TimetableRecord.university_id == user.university_id)
    if role_name == "student":
        q = q.filter(TimetableRecord.status == "published")
    if payload.timetable_id:
        q = q.filter(TimetableRecord.id == payload.timetable_id)
    tt = q.order_by(TimetableRecord.created_at.desc()).first()

    assignments = _tt_assignments(tt) if tt else []
    rooms = [r.room_code for r in db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()]
    fac_list = [
        {"faculty_code": f.faculty_code, "name": f.name, "department_name": f.department_name, "max_hours_per_week": f.max_hours_per_week}
        for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
    ]
    docs = [
        {"id": d.id, "title": d.title, "category": d.category, "content": d.content}
        for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.university_id == user.university_id).all()
    ]

    result = run_multi_agent_workflow(
        message=payload.message,
        user_role=role_name,
        assignments=assignments,
        rooms=rooms,
        faculty_records=fac_list,
        knowledge_docs=docs,
    )

    db.add(
        AgentExecutionRun(
            university_id=user.university_id,
            user_id=user.id,
            intent=result["intent"],
            agents_invoked_json=result["agents_invoked"],
            blocked=result["blocked"],
            execution_time_ms=result["execution_time_ms"],
        )
    )
    db.commit()

    if result["blocked"] and result["intent"] == "blocked_security":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result["reply"])
    if result["blocked"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=result["reply"])
    return result


@router.get("/agents/runs")
def list_agent_runs(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    runs = (
        db.query(AgentExecutionRun)
        .filter(AgentExecutionRun.university_id == user.university_id)
        .order_by(AgentExecutionRun.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "intent": r.intent,
                "agents_invoked": r.agents_invoked_json,
                "blocked": r.blocked,
                "execution_time_ms": r.execution_time_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }


# ---------------------------------------------------------------------------
# 2. Google OR-Tools CP-SAT, Hybrid & Multi-Objective Pareto Optimization
# ---------------------------------------------------------------------------
class CpSatRequest(BaseModel):
    courses: List[Dict[str, Any]]
    rooms: List[Dict[str, Any]]
    slots: List[Dict[str, Any]]
    cohorts: Dict[str, int] = Field(default_factory=dict)
    locked_assignments: List[Dict[str, Any]] = Field(default_factory=list)
    holidays: List[str] = Field(default_factory=list)
    objective_profile: str = "balanced"
    time_limit_seconds: float = Field(default=10.0, ge=0.5, le=60.0)
    seed: int = 42


@router.post("/optimize/cpsat")
def run_cpsat_optimizer(
    payload: CpSatRequest,
    user: User = Depends(require_roles("admin")),
):
    return solve_with_cpsat(**payload.model_dump())


@router.post("/optimize/pareto")
def run_pareto_optimizer(
    payload: CpSatRequest,
    user: User = Depends(require_roles("admin")),
):
    return generate_pareto_alternatives(
        courses=payload.courses,
        rooms=payload.rooms,
        slots=payload.slots,
        cohorts=payload.cohorts,
        time_limit_seconds=min(payload.time_limit_seconds, 10.0),
    )


@router.get("/optimize/recommend")
def get_algorithm_recommendation(
    num_courses: int = Query(default=25, ge=1),
    num_rooms: int = Query(default=8, ge=1),
    num_locked: int = Query(default=0, ge=0),
    max_runtime_sec: float = Query(default=10.0, gt=0),
    user: User = Depends(get_current_user),
):
    return recommend_optimization_algorithm(num_courses, num_rooms, num_locked, max_runtime_sec)


# ---------------------------------------------------------------------------
# 3. Neuro-Symbolic Rules & Explainable AI (XAI)
# ---------------------------------------------------------------------------
@router.get("/explain/{timetable_id}/assignment/{assignment_id}")
def explain_assignment(
    timetable_id: int,
    assignment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    assignments = _tt_assignments(tt)
    target = next((a for a in assignments if a["id"] == assignment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    return explain_assignment_decision(target, assignments)


@router.get("/symbolic-rules/{timetable_id}")
def check_symbolic_rules(
    timetable_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    return evaluate_symbolic_rules(_tt_assignments(tt))


# ---------------------------------------------------------------------------
# 4. Isolated What-If Simulator
# ---------------------------------------------------------------------------
class WhatIfRequest(BaseModel):
    timetable_id: int
    name: str = "What-If Scenario"
    scenario_type: str = Field(..., description="faculty_unavailable | rooms_closed | holiday_added | enrollment_increase")
    parameters: Dict[str, Any] = Field(default_factory=dict)


@router.post("/simulate/what-if", status_code=status.HTTP_201_CREATED)
def run_what_if(
    payload: WhatIfRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == payload.timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    rooms = [r.room_code for r in db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()]
    fac_list = [
        {"faculty_code": f.faculty_code, "name": f.name, "department_name": f.department_name, "max_hours_per_week": f.max_hours_per_week}
        for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
    ]

    result = run_what_if_simulation(payload.scenario_type, payload.parameters, _tt_assignments(tt), rooms, fac_list)
    scenario = SimulationScenario(
        university_id=user.university_id,
        timetable_id=tt.id,
        name=payload.name,
        scenario_type=payload.scenario_type,
        parameters_json=payload.parameters,
        result_json=result,
        created_by_user_id=user.id,
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return {"scenario_id": scenario.id, "name": scenario.name, **result}


@router.get("/simulate/scenarios")
def list_scenarios(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(SimulationScenario)
        .filter(SimulationScenario.university_id == user.university_id)
        .order_by(SimulationScenario.created_at.desc())
        .limit(30)
        .all()
    )
    return {
        "items": [
            {
                "id": s.id,
                "name": s.name,
                "scenario_type": s.scenario_type,
                "timetable_id": s.timetable_id,
                "result": s.result_json,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in items
        ]
    }


# ---------------------------------------------------------------------------
# 5. Authorized Knowledge Base & Policy RAG
# ---------------------------------------------------------------------------
class KnowledgeDocCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    category: str = "policy"
    content: str = Field(..., min_length=10)


@router.post("/knowledge/documents", status_code=status.HTTP_201_CREATED)
def add_knowledge_document(
    payload: KnowledgeDocCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    doc = KnowledgeDocument(
        university_id=user.university_id,
        title=payload.title,
        category=payload.category,
        content=payload.content,
        created_by_user_id=user.id,
    )
    db.add(doc)
    record_audit_log(db, "knowledge.document_add", "knowledge_document", payload.title, user=user)
    db.commit()
    db.refresh(doc)
    return {"id": doc.id, "title": doc.title, "category": doc.category}


@router.get("/knowledge/search")
def search_knowledge_base(
    q: str = Query(..., min_length=2),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = [
        {"id": d.id, "title": d.title, "category": d.category, "content": d.content}
        for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.university_id == user.university_id).all()
    ]
    return {"query": q, "results": retrieve_knowledge_chunks(q, docs, top_k=5)}
