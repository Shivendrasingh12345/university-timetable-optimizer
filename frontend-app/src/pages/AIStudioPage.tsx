import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { BookOpen, Bot, Cpu, FlaskConical, ShieldCheck, Sparkles } from "lucide-react";
import { Alert, Badge, Button, Card, Input } from "@/components/ui";
import { ApiError, phase4AiApi, timetableApi } from "@/services/apiClient";

type StudioTab = "agents" | "whatif" | "knowledge" | "symbolic";

export default function AIStudioPage() {
  const [tab, setTab] = useState<StudioTab>("agents");
  const [agentInput, setAgentInput] = useState("");
  const [agentRes, setAgentRes] = useState<{
    intent: string;
    reply: string;
    agents_invoked: string[];
    execution_trace: Array<{ step: number; agent: string; status: string }>;
    execution_time_ms: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  // What-If state
  const [scenarioType, setScenarioType] = useState("faculty_unavailable");
  const [simTarget, setSimTarget] = useState("F1");
  const [simResult, setSimResult] = useState<{ summary: string; affected_classes_count: number; is_hypothetical_estimate: boolean } | null>(null);

  // Knowledge RAG state
  const [ragQuery, setRagQuery] = useState("");
  const [ragHits, setRagHits] = useState<Array<{ title: string; category: string; relevance_score: number; excerpt: string }>>([]);

  const { data: savedList } = useQuery({
    queryKey: ["p4-timetables"],
    queryFn: () => timetableApi.listSaved(1, 10),
  });
  const activeTtId = savedList?.items?.[0]?.id;

  const { data: algoRec } = useQuery({
    queryKey: ["p4-algo-rec"],
    queryFn: () => phase4AiApi.recommendAlgorithm(30, 10, 2),
  });

  const { data: symRules } = useQuery({
    queryKey: ["p4-sym-rules", activeTtId],
    queryFn: () => phase4AiApi.checkSymbolicRules(activeTtId!),
    enabled: Boolean(activeTtId) && tab === "symbolic",
  });

  const agentMut = useMutation({
    mutationFn: () => phase4AiApi.multiAgentChat(agentInput, activeTtId),
    onSuccess: (res) => {
      setError(null);
      setAgentRes(res);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Agent execution failed."),
  });

  const simMut = useMutation({
    mutationFn: () =>
      phase4AiApi.runWhatIf({
        timetable_id: activeTtId!,
        name: `Scenario: ${scenarioType}`,
        scenario_type: scenarioType,
        parameters: scenarioType === "rooms_closed" ? { room_code: simTarget, day: "Monday" } : { faculty_code: simTarget, day: "Monday" },
      }),
    onSuccess: (res) => {
      setError(null);
      setSimResult(res);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Simulation failed."),
  });

  const ragMut = useMutation({
    mutationFn: () => phase4AiApi.searchKnowledge(ragQuery),
    onSuccess: (res) => setRagHits(res.results),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Sparkles className="h-6 w-6 text-blue-600" /> Advanced AI Studio (Phase 4)
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Multi-Agent Orchestration, Google OR-Tools CP-SAT, Neuro-Symbolic Rules, What-If Simulator &amp; Policy RAG.
          </p>
        </div>
        {algoRec && (
          <Badge variant="primary" className="px-3 py-1">
            Recommended Engine: {algoRec.recommended_algorithm.toUpperCase()}
          </Badge>
        )}
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        <Button size="sm" variant={tab === "agents" ? "primary" : "outline"} onClick={() => setTab("agents")}>
          <Bot className="h-4 w-4" /> Multi-Agent Console
        </Button>
        <Button size="sm" variant={tab === "whatif" ? "primary" : "outline"} onClick={() => setTab("whatif")}>
          <FlaskConical className="h-4 w-4" /> What-If Simulator
        </Button>
        <Button size="sm" variant={tab === "knowledge" ? "primary" : "outline"} onClick={() => setTab("knowledge")}>
          <BookOpen className="h-4 w-4" /> Policy Knowledge RAG
        </Button>
        <Button size="sm" variant={tab === "symbolic" ? "primary" : "outline"} onClick={() => setTab("symbolic")}>
          <ShieldCheck className="h-4 w-4" /> Neuro-Symbolic Rules
        </Button>
      </div>

      {tab === "agents" && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">10-Agent Orchestrated Assistant</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (agentInput.trim()) agentMut.mutate();
            }}
            className="flex gap-2"
          >
            <Input
              value={agentInput}
              onChange={(e) => setAgentInput(e.target.value)}
              placeholder="Ask e.g. 'Check conflicts', 'Recommend algorithm', 'Explain assignment', 'What if F1 is unavailable'..."
            />
            <Button type="submit" disabled={agentMut.isPending}>
              {agentMut.isPending ? "Running..." : "Run Agents"}
            </Button>
          </form>

          {agentRes && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="primary">Intent: {agentRes.intent}</Badge>
                <Badge variant="teal">{agentRes.execution_time_ms} ms</Badge>
                {agentRes.agents_invoked.map((a) => (
                  <Badge key={a} variant="neutral">{a}</Badge>
                ))}
              </div>
              <p className="text-sm">{agentRes.reply}</p>
            </div>
          )}
        </Card>
      )}

      {tab === "whatif" && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">Isolated What-If Scenario Simulator</h2>
          <p className="text-xs text-slate-500">Hypothetical simulations never modify your published timetable.</p>
          <div className="grid sm:grid-cols-3 gap-3">
            <select value={scenarioType} onChange={(e) => setScenarioType(e.target.value)} className="h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm">
              <option value="faculty_unavailable">Faculty Unavailable</option>
              <option value="rooms_closed">Room Closed</option>
              <option value="holiday_added">Saturday / Day Holiday</option>
              <option value="enrollment_increase">Enrollment +20%</option>
            </select>
            <Input value={simTarget} onChange={(e) => setSimTarget(e.target.value)} placeholder="Target (F1 / R101)" />
            <Button onClick={() => simMut.mutate()} disabled={!activeTtId || simMut.isPending}>
              Run Isolated Simulation
            </Button>
          </div>
          {simResult && (
            <Alert variant="info" title="Hypothetical Simulation Estimate">
              {simResult.summary} (Affected classes: {simResult.affected_classes_count})
            </Alert>
          )}
        </Card>
      )}

      {tab === "knowledge" && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">Authorized Policy Knowledge RAG</h2>
          <form onSubmit={(e) => { e.preventDefault(); if (ragQuery.trim()) ragMut.mutate(); }} className="flex gap-2">
            <Input value={ragQuery} onChange={(e) => setRagQuery(e.target.value)} placeholder="Search university scheduling policies..." />
            <Button type="submit">Search</Button>
          </form>
          {ragHits.length > 0 && (
            <div className="space-y-2">
              {ragHits.map((h, i) => (
                <div key={i} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm">
                  <div className="flex justify-between">
                    <strong>{h.title}</strong>
                    <Badge variant="teal">Score {h.relevance_score}</Badge>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">{h.excerpt}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {tab === "symbolic" && (
        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-indigo-600" /> Neuro-Symbolic Rule Evaluation
          </h2>
          {symRules ? (
            <div className="space-y-2">
              <Badge variant={symRules.all_hard_rules_satisfied ? "success" : "error"}>
                {symRules.all_hard_rules_satisfied ? "All Hard Policy Rules Satisfied" : `${symRules.triggered_rules.length} Rule Violation(s)`}
              </Badge>
              <p className="text-xs text-slate-500">Rules evaluated: {symRules.rules_checked}</p>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Save a timetable to evaluate symbolic policy rules.</p>
          )}
        </Card>
      )}
    </div>
  );
}
