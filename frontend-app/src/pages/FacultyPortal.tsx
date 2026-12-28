import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bot, CalendarDays, Clock, MapPin } from "lucide-react";
import { Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { timetableApi } from "@/services/apiClient";
import type { TimetableAssignment } from "@/types/api";

export default function FacultyPortal() {
  const { user } = useAuth();
  const facultyCode = user?.faculty_code || undefined;

  const { data, isLoading } = useQuery({
    queryKey: ["faculty-timetable", facultyCode],
    queryFn: () => timetableApi.getFilteredTimetable({ faculty_id: facultyCode }),
  });

  const entries = ((data?.entries || []) as TimetableAssignment[]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Faculty Portal</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Welcome, {user?.full_name} {facultyCode ? `(${facultyCode})` : ""} — view your weekly teaching schedule and workload.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/app/timetable"><Button size="sm" variant="outline"><CalendarDays className="h-4 w-4" /> Full Calendar</Button></Link>
          <Link to="/app/assistant"><Button size="sm"><Bot className="h-4 w-4" /> Ask AI Assistant</Button></Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-5">
          <p className="text-xs text-slate-500">Assigned Weekly Sessions</p>
          <p className="mt-1 text-2xl font-bold">{entries.length}</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500">Distinct Courses</p>
          <p className="mt-1 text-2xl font-bold">{new Set(entries.map((e) => e.course_id || e.course_code)).size}</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500">Lab Sessions</p>
          <p className="mt-1 text-2xl font-bold">{entries.filter((e) => e.requires_lab).length}</p>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-4">Your Assigned Teaching Schedule</h2>
        {isLoading ? (
          <Skeleton className="h-40" />
        ) : !entries.length ? (
          <EmptyState
            icon={<CalendarDays className="h-10 w-10" />}
            title="No assigned classes found"
            description="Your teaching schedule will appear here once an administrator publishes the timetable."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {entries.map((e, idx) => (
              <div key={idx} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <Badge variant={e.requires_lab ? "teal" : "primary"}>
                    {e.course_id || e.course_code}
                  </Badge>
                  <span className="text-xs font-medium text-slate-500">{e.day}</span>
                </div>
                <p className="text-sm font-semibold">{e.course_name}</p>
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1"><Clock className="h-3.5 w-3.5" /> {e.start_time}–{e.end_time}</span>
                  <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> {e.room_name || e.room_id || e.room_code}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
