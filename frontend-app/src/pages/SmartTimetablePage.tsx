import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, Download, Maximize2, Printer, Search } from "lucide-react";
import { Badge, Button, Card, EmptyState, Input, Modal, Skeleton } from "@/components/ui";
import { timetableApi } from "@/services/apiClient";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

interface Entry {
  assignment_id?: string;
  course_id?: string;
  course_code?: string;
  course_name: string;
  faculty_id?: string;
  faculty_name?: string;
  room_id?: string;
  room_name?: string;
  cohort_id?: string;
  cohort_name?: string;
  day: string;
  start_time: string;
  end_time: string;
  requires_lab?: boolean;
  is_locked?: boolean;
}

export default function SmartTimetablePage() {
  const [search, setSearch] = useState("");
  const [dayFilter, setDayFilter] = useState("");
  const [viewMode, setViewMode] = useState<"weekly" | "daily">("weekly");
  const [selected, setSelected] = useState<Entry | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["smart-timetable", dayFilter],
    queryFn: () => timetableApi.getFilteredTimetable({ day: dayFilter || undefined }),
  });

  const entries = useMemo(() => {
    const raw = (data?.entries || []) as Entry[];
    if (!search.trim()) return raw;
    const q = search.toLowerCase();
    return raw.filter((e) =>
      [e.course_name, e.course_id, e.faculty_name, e.room_name, e.cohort_name]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q))
    );
  }, [data, search]);

  const timeSlots = useMemo(() => {
    const set = new Set(entries.map((e) => `${e.start_time} - ${e.end_time}`));
    return Array.from(set).sort();
  }, [entries]);

  const visibleDays = viewMode === "daily" && dayFilter ? [dayFilter] : DAYS;

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Smart Timetable</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Interactive weekly &amp; daily calendar with live filtering, class details, print, and PDF/CSV export.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => window.print()}>
            <Printer className="h-4 w-4" /> Print
          </Button>
          <a href={`/api/export/csv${dayFilter ? `?day=${encodeURIComponent(dayFilter)}` : ""}`}>
            <Button variant="outline" size="sm"><Download className="h-4 w-4" /> CSV</Button>
          </a>
          <a href={`/api/export/pdf${dayFilter ? `?day=${encodeURIComponent(dayFilter)}` : ""}`}>
            <Button size="sm"><Download className="h-4 w-4" /> PDF</Button>
          </a>
        </div>
      </div>

      {/* Filter Bar */}
      <Card className="no-print p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search course, faculty, room, or section..."
            className="pl-9"
          />
        </div>
        <select
          aria-label="Filter by day"
          value={dayFilter}
          onChange={(e) => setDayFilter(e.target.value)}
          className="h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm"
        >
          <option value="">All Days</option>
          {DAYS.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 p-0.5">
          <button
            onClick={() => setViewMode("weekly")}
            className={`px-3 py-1.5 text-xs font-medium rounded-md ${
              viewMode === "weekly" ? "bg-blue-600 text-white" : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Weekly
          </button>
          <button
            onClick={() => {
              setViewMode("daily");
              if (!dayFilter) setDayFilter("Monday");
            }}
            className={`px-3 py-1.5 text-xs font-medium rounded-md ${
              viewMode === "daily" ? "bg-blue-600 text-white" : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Daily
          </button>
        </div>
      </Card>

      {/* Calendar Grid */}
      {isLoading ? (
        <Skeleton className="h-96" />
      ) : !entries.length ? (
        <EmptyState
          icon={<CalendarDays className="h-10 w-10" />}
          title="No matching classes"
          description="Try clearing your search or day filter, or generate a timetable from Optimization Studio."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60">
                <th className="p-3 font-semibold text-slate-500 w-32">Time Slot</th>
                {visibleDays.map((d) => (
                  <th key={d} className="p-3 font-semibold text-slate-700 dark:text-slate-200 min-w-[165px]">
                    {d}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {timeSlots.map((slot) => (
                <tr key={slot}>
                  <td className="p-3 font-medium text-slate-500 align-top whitespace-nowrap">{slot}</td>
                  {visibleDays.map((d) => {
                    const cellEntries = entries.filter(
                      (e) => e.day === d && `${e.start_time} - ${e.end_time}` === slot
                    );
                    return (
                      <td key={d} className="p-2 align-top space-y-2">
                        {cellEntries.map((e, i) => (
                          <button
                            key={i}
                            onClick={() => setSelected(e)}
                            className={`w-full text-left rounded-lg border p-2.5 transition hover:shadow-sm ${
                              e.requires_lab
                                ? "border-teal-200 bg-teal-50/70 dark:border-teal-900 dark:bg-teal-950/40"
                                : "border-blue-200 bg-blue-50/70 dark:border-blue-900 dark:bg-blue-950/40"
                            }`}
                          >
                            <div className="flex items-center justify-between gap-1">
                              <span className="font-bold text-slate-900 dark:text-white">
                                {e.course_id || e.course_code}
                              </span>
                              <Badge variant={e.requires_lab ? "teal" : "primary"}>
                                {e.requires_lab ? "Lab" : "Lecture"}
                              </Badge>
                            </div>
                            <p className="mt-1 font-medium text-slate-700 dark:text-slate-200 line-clamp-1">
                              {e.course_name}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500">
                              {e.faculty_name || e.faculty_id} • {e.room_name || e.room_id}
                            </p>
                            <p className="text-[11px] text-slate-400">{e.cohort_name || e.cohort_id}</p>
                          </button>
                        ))}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Class Details Dialog */}
      <Modal open={Boolean(selected)} onClose={() => setSelected(null)} title={selected?.course_name || "Class Details"}>
        {selected && (
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div><dt className="text-xs text-slate-500">Course Code</dt><dd className="font-semibold">{selected.course_id || selected.course_code}</dd></div>
            <div><dt className="text-xs text-slate-500">Session Type</dt><dd>{selected.requires_lab ? "Laboratory" : "Lecture"}</dd></div>
            <div><dt className="text-xs text-slate-500">Faculty</dt><dd>{selected.faculty_name || selected.faculty_id}</dd></div>
            <div><dt className="text-xs text-slate-500">Classroom</dt><dd>{selected.room_name || selected.room_id}</dd></div>
            <div><dt className="text-xs text-slate-500">Student Section</dt><dd>{selected.cohort_name || selected.cohort_id}</dd></div>
            <div><dt className="text-xs text-slate-500">Schedule</dt><dd>{selected.day}, {selected.start_time}–{selected.end_time}</dd></div>
          </dl>
        )}
      </Modal>
    </div>
  );
}
