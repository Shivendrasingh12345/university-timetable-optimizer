import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { Badge, Card, EmptyState, Skeleton } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { timetableApi } from "@/services/apiClient";

export default function NotificationsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const { data: logs, isLoading } = useQuery({
    queryKey: ["audit-notifications"],
    queryFn: () => timetableApi.listAuditLogs(1, 30),
    enabled: isAdmin,
  });

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Notifications &amp; Activity</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real backend scheduling, optimization, and security events.
        </p>
      </div>

      <Card className="p-5">
        {!isAdmin ? (
          <EmptyState
            icon={<Bell className="h-10 w-10" />}
            title="You're all caught up"
            description="Published timetable updates and class change alerts will appear here."
          />
        ) : isLoading ? (
          <Skeleton className="h-40" />
        ) : !logs?.items?.length ? (
          <EmptyState
            icon={<Bell className="h-10 w-10" />}
            title="No recent activity"
            description="System audit events will appear here as actions occur."
          />
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {logs.items.map((l) => (
              <div key={l.id} className="py-3 flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium">{l.action}</p>
                  <p className="text-xs text-slate-500">
                    {l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""} • {l.created_at ? new Date(l.created_at).toLocaleString() : ""}
                  </p>
                </div>
                <Badge variant="primary">{l.entity_type}</Badge>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
