import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Alert, Card, Skeleton } from "@/components/ui";
import { timetableApi } from "@/services/apiClient";

export default function AnalyticsPage() {
  const { data: facultyData, isLoading: loadingFac, error: facErr } = useQuery({
    queryKey: ["analytics-faculty"],
    queryFn: () => timetableApi.getFacultyWorkload(),
  });

  const { data: roomData, isLoading: loadingRooms } = useQuery({
    queryKey: ["analytics-rooms"],
    queryFn: () => timetableApi.getRoomUtilization(),
  });

  const facultyRows = ((facultyData?.faculty || []) as Array<Record<string, unknown>>).slice(0, 12);
  const roomRows = ((roomData?.rooms || []) as Array<Record<string, unknown>>).slice(0, 12);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Advanced Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Live faculty workload distribution and classroom utilization calculated from backend schedules.
        </p>
      </div>

      {facErr && <Alert variant="error">{(facErr as Error).message}</Alert>}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Faculty Workload (Teaching Hours)</h2>
          {loadingFac ? (
            <Skeleton className="h-72" />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={facultyRows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="faculty_name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="teaching_hours" name="Hours" fill="#2563EB" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Classroom Utilization (%)</h2>
          {loadingRooms ? (
            <Skeleton className="h-72" />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={roomRows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="room_name" tick={{ fontSize: 11 }} />
                  <YAxis unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="utilization_percentage" name="Utilization %" fill="#14B8A6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
