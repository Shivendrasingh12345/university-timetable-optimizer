import React, { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Cpu, Play, Save } from "lucide-react";
import { Alert, Badge, Button, Card, Input } from "@/components/ui";
import { timetableApi, ApiError } from "@/services/apiClient";

export default function OptimizationStudioPage() {
  const qc = useQueryClient();
  const [algorithm, setAlgorithm] = useState<"greedy" | "ga">("ga");
  const [populationSize, setPopulationSize] = useState(30);
  const [generations, setGenerations] = useState(40);
  const [mutationRate, setMutationRate] = useState(0.15);
  const [crossoverRate, setCrossoverRate] = useState(0.8);
  const [seed, setSeed] = useState(42);
  const [timetableName, setTimetableName] = useState("Spring 2026 Optimized Schedule");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const runMutation = useMutation({
    mutationFn: async () => {
      if (algorithm === "greedy") {
        return timetableApi.runGreedy();
      }
      return timetableApi.runGenetic({
        population_size: populationSize,
        generations,
        mutation_rate: mutationRate,
        crossover_rate: crossoverRate,
        seed,
      });
    },
    onSuccess: (data) => {
      setResult(data);
      setStatusMsg({ type: "success", text: `${algorithm.toUpperCase()} optimization completed.` });
      qc.invalidateQueries({ queryKey: ["analytics-overview"] });
      qc.invalidateQueries({ queryKey: ["smart-timetable"] });
    },
    onError: (err) => {
      setStatusMsg({ type: "error", text: err instanceof ApiError ? err.message : "Optimization failed." });
    },
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      const metrics = (result?.metrics || {}) as Record<string, number>;
      const assignments = (result?.schedule || []) as Record<string, unknown>[];
      return timetableApi.saveTimetable({
        name: timetableName,
        algorithm,
        fitness_score: Number(metrics.fitness_score || 0),
        hard_violations: Number(metrics.hard_conflicts || metrics.hard_violations || 0),
        soft_penalties: Number(metrics.soft_penalties || 0),
        assignments,
      });
    },
    onSuccess: (saved) => {
      setStatusMsg({ type: "success", text: `Saved "${saved.name}" permanently (ID #${saved.id}, v1).` });
      qc.invalidateQueries({ queryKey: ["saved-timetables-recent"] });
    },
    onError: (err) => {
      setStatusMsg({ type: "error", text: err instanceof ApiError ? err.message : "Failed to save timetable." });
    },
  });

  const metrics = (result?.metrics || {}) as Record<string, number>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Optimization Studio</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure and run the deterministic Greedy Baseline or Multi-Objective Genetic Algorithm.
        </p>
      </div>

      {statusMsg && <Alert variant={statusMsg.type}>{statusMsg.text}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-blue-600" /> Algorithm Configuration
          </h2>
          <div>
            <label className="block text-xs font-medium mb-1">Algorithm</label>
            <select
              value={algorithm}
              onChange={(e) => setAlgorithm(e.target.value as "greedy" | "ga")}
              className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm"
            >
              <option value="greedy">Greedy Baseline Heuristic</option>
              <option value="ga">Multi-Objective Genetic Algorithm</option>
            </select>
          </div>

          {algorithm === "ga" && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Population Size</label>
                <Input type="number" min={10} max={200} value={populationSize} onChange={(e) => setPopulationSize(Number(e.target.value))} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Generations</label>
                <Input type="number" min={5} max={500} value={generations} onChange={(e) => setGenerations(Number(e.target.value))} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Mutation Rate</label>
                <Input type="number" step="0.05" min={0} max={1} value={mutationRate} onChange={(e) => setMutationRate(Number(e.target.value))} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Crossover Rate</label>
                <Input type="number" step="0.05" min={0} max={1} value={crossoverRate} onChange={(e) => setCrossoverRate(Number(e.target.value))} />
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-medium mb-1">Random Seed</label>
                <Input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} />
              </div>
            </div>
          )}

          <Button className="w-full" onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
            <Play className="h-4 w-4" />
            {runMutation.isPending ? "Running Optimization..." : `Run ${algorithm.toUpperCase()} Optimizer`}
          </Button>
        </Card>

        <Card className="p-5 lg:col-span-2 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Measured Optimization Output</h2>
            {result && <Badge variant="success">Completed</Badge>}
          </div>

          {!result ? (
            <p className="text-sm text-slate-500">
              Run Greedy or Genetic Algorithm to inspect actual fitness score, hard conflicts, soft penalties, and execution time.
            </p>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-3.5">
                  <p className="text-xs text-slate-500">Fitness Score</p>
                  <p className="text-xl font-bold mt-1">{Number(metrics.fitness_score || 0).toFixed(2)}</p>
                </div>
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-3.5">
                  <p className="text-xs text-slate-500">Hard Conflicts</p>
                  <p className="text-xl font-bold mt-1">{metrics.hard_conflicts ?? metrics.hard_violations ?? 0}</p>
                </div>
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-3.5">
                  <p className="text-xs text-slate-500">Soft Penalties</p>
                  <p className="text-xl font-bold mt-1">{Number(metrics.soft_penalties || 0).toFixed(2)}</p>
                </div>
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-3.5">
                  <p className="text-xs text-slate-500">Scheduled</p>
                  <p className="text-xl font-bold mt-1">{Array.isArray(result.schedule) ? result.schedule.length : 0}</p>
                </div>
              </div>

              <div className="border-t border-slate-200 dark:border-slate-800 pt-4 flex flex-col sm:flex-row gap-3">
                <Input
                  value={timetableName}
                  onChange={(e) => setTimetableName(e.target.value)}
                  placeholder="Timetable name..."
                />
                <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
                  <Save className="h-4 w-4" />
                  {saveMutation.isPending ? "Saving..." : "Save to Database"}
                </Button>
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
