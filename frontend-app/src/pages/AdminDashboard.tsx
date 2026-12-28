import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  Building2,
  CalendarCheck,
  Cpu,
  GraduationCap,
  History,
  Users,
} from "lucide-react";
import { Alert, Badge, Button, Card, Skeleton } from "@/components/ui";
import { timetableApi } from "@/services/apiClient";

export default function AdminDashboard() {
  const { data: overview, isLoading, error } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => timetableApi.getAnalyticsOverview(),
  });

  const { data: jobsData } = useQuery({
    queryKey: ["optimization-jobs"],
    queryFn: () => timetableApi.listJobs(),
  });

  const { data: savedData } = useQuery({
    queryKey: ["saved-timetables-recent"],
    queryFn: () => timetableApi.listSaved(1, 5),
  });

  const ov = (overview || {}) as Record<string, Record<string, number | string>>;
  const kpis = [
    {
      label: "Scheduled Classes",
      value: ov.scheduled_classes?.scheduled_sessions ?? "—",
      sub: `${ov.scheduled_classes?.completion_percentage ?? 0}% complete`,
      icon: CalendarCheck,
      color: "text-blue-600 bg-blue-50 dark:bg-blue-950",
    },
    {
      label: "Total Faculty",
      value: ov.faculty_workload?.total_faculty ?? "—",
      sub: `Avg ${ov.faculty_workload?.average_workload ?? 0} hrs/wk`,
      icon: Users,
      color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950",
    },
    {
      label: "Classrooms",
      value: ov.room_utilization?.total_classrooms ?? "—",
      sub: `${ov.room_utilization?.utilization_percentage ?? 0}% utilization`,
      icon: Building2,
      color: "text-teal-600 bg-teal-50 dark:bg-teal-950",
    },
    {
      label: "Hard Conflicts",
      value: ov.scheduling_conflicts?.total_hard_violations ?? "—",
      sub: "Live validator count",
      icon: AlertTriangle,
      color: "text-amber-600 bg-amber-50 dark:bg-amber-950",
    },
    {
      label: "Fitness Score",
      value: ov.optimization_score?.current_fitness ?? "—",
      sub: String(ov.optimization_score?.algorithm || "Active schedule"),
      icon: Cpu,
      color: "text-green-600 bg-green-50 dark:bg-green-950",
    },
    {
      label: "Unscheduled",
      value: ov.unscheduled_classes?.unscheduled_count ?? "—",
      sub: "Required sessions remaining",
      icon: BookOpen,
      color: "text-red-600 bg-red-50 dark:bg-red-950",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Administrator Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time university scheduling metrics, optimization jobs, and timetable versions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/app/optimization">
            <Button size="sm"><Cpu className="h-4 w-4" /> Optimization Studio</Button>
          </Link>
          <Link to="/app/timetable">
            <Button variant="outline" size="sm"><CalendarCheck className="h-4 w-4" /> View Timetable</Button>
          </Link>
          <Link to="/app/academic/courses">
            <Button variant="outline" size="sm"><GraduationCap className="h-4 w-4" /> Manage Data</Button>
          </Link>
        </div>
      </div>

      {error && (
        <Alert variant="error" title="Unable to load live metrics">
          {(error as Error).message}
        </Alert>
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {isLoading
          ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-28" />)
          : kpis.map((k) => (
              <Card key={k.label} className="p-5 flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{k.label}</p>
                  <p className="mt-1.5 text-2xl font-bold">{String(k.value)}</p>
                  <p className="mt-1 text-xs text-slate-500">{k.sub}</p>
                </div>
                <div className={`rounded-xl p-2.5 ${k.color}`}>
                  <k.icon className="h-5 w-5" />
                </div>
              </Card>
            ))}
      </div>

      {/* Recent Saved Timetables & Jobs */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <History className="h-4 w-4 text-blue-600" /> Recent Saved Timetables
            </h2>
            <Link to="/app/history" className="text-xs font-medium text-blue-600 hover:underline">
              View all
            </Link>
          </div>
          {!savedData?.items?.length ? (
            <p className="text-sm text-slate-500">No saved timetables yet. Run an optimization to save one.</p>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-800">
              {savedData.items.map((t) => (
                <div key={t.id} className="py-3 flex items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium">{t.name}</p>
                    <p className="text-xs text-slate-500">
                      {t.algorithm.toUpperCase()} • v{t.current_version} • Fitness {t.fitness_score.toFixed(1)}
                    </p>
                  </div>
                  <Badge variant={t.status === "published" ? "success" : "primary"}>{t.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Cpu className="h-4 w-4 text-indigo-600" /> Recent Optimization Jobs
            </h2>
            <Link to="/app/optimization" className="text-xs font-medium text-blue-600 hover:underline">
              New job
            </Link>
          </div>
          {!jobsData?.items?.length ? (
            <p className="text-sm text-slate-500">No background optimization jobs submitted yet.</p>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-800">
              {jobsData.items.slice(0, 5).map((j) => (
                <div key={String(j.id)} className="py-3 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium">Job #{String(j.id)} ({j.algorithm.toUpperCase()})</p>
                    <p className="text-xs text-slate-500">
                      {j.created_at ? new Date(j.created_at).toLocaleString() : ""}
                    </p>
                  </div>
                  <Badge
                    variant={
                      j.status === "completed" ? "success" : j.status === "failed" ? "error" : "warning"
                    }
                  >
                    {j.status}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
