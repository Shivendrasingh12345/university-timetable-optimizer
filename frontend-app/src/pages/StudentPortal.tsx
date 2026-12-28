import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bot, CalendarDays, Clock, Download, MapPin } from "lucide-react";
import { Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { timetableApi } from "@/services/apiClient";

export default function StudentPortal() {
  const { user } = useAuth();
  const cohortCode = user?.cohort_code || undefined;

  const { data: savedList, isLoading } = useQuery({
    queryKey: ["student-published-timetables"],
    queryFn: () => timetableApi.listSaved(1, 10),
  });

  const published = savedList?.items?.filter((t) => t.status === "published") || [];

  const { data: liveSchedule } = useQuery({
    queryKey: ["student-live-schedule", cohortCode],
    queryFn: () => timetableApi.getFilteredTimetable({ cohort_id: cohortCode }),
  });

  const entries = ((liveSchedule?.entries || []) as Array<Record<string, unknown>>);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Student Portal</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Welcome, {user?.full_name} {cohortCode ? `• Section ${cohortCode}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={`/api/export/csv${cohortCode ? `?cohort_id=${encodeURIComponent(cohortCode)}` : ""}`}>
            <Button size="sm" variant="outline"><Download className="h-4 w-4" /> Export CSV</Button>
          </a>
          <Link to="/app/assistant"><Button size="sm"><Bot className="h-4 w-4" /> AI Assistant</Button></Link>
        </div>
      </div>

      <Card className="p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold">Published Timetables</h2>
          <Badge variant="success">{published.length} Published</Badge>
        </div>
        {isLoading ? (
          <Skeleton className="h-24" />
        ) : !published.length ? (
          <p className="text-sm text-slate-500">
            No published timetables in PostgreSQL yet. Showing active section schedule below when available.
          </p>
        ) : (
          <div className="space-y-2">
            {published.map((t) => (
              <div key={t.id} className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                <div>
                  <p className="text-sm font-medium">{t.name}</p>
                  <p className="text-xs text-slate-500">Version {t.current_version} • {t.algorithm.toUpperCase()}</p>
                </div>
                <Badge variant="success">Published</Badge>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-4">Weekly Section Schedule</h2>
        {!entries.length ? (
          <EmptyState
            icon={<CalendarDays className="h-10 w-10" />}
            title="No classes scheduled for your section yet"
            description="Check back once your department publishes the semester timetable."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {entries.slice(0, 18).map((e, idx) => (
              <div key={idx} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <Badge variant="primary">{String(e.course_id || e.course_code || "")}</Badge>
                  <span className="text-xs font-medium text-slate-500">{String(e.day || "")}</span>
                </div>
                <p className="text-sm font-semibold">{String(e.course_name || "")}</p>
                <p className="text-xs text-slate-500">{String(e.faculty_name || e.faculty_id || "")}</p>
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1"><Clock className="h-3.5 w-3.5" /> {String(e.start_time)}–{String(e.end_time)}</span>
                  <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> {String(e.room_name || e.room_id || "")}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
