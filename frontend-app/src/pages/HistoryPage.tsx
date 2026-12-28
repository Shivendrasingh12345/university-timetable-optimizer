import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { History, RotateCcw } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState, Modal, Skeleton } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { timetableApi, ApiError } from "@/services/apiClient";
import type { SavedTimetable } from "@/types/api";

const NEXT_STATUS: Record<string, string | null> = {
  draft: "under_review",
  under_review: "approved",
  approved: "published",
  published: "archived",
  archived: "draft",
};

export default function HistoryPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role === "admin";
  const [selectedTt, setSelectedTt] = useState<SavedTimetable | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["history-timetables"],
    queryFn: () => timetableApi.listSaved(1, 50),
  });

  const { data: versionsData } = useQuery({
    queryKey: ["timetable-versions", selectedTt?.id],
    queryFn: () => timetableApi.listVersions(selectedTt!.id),
    enabled: Boolean(selectedTt),
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => timetableApi.transitionStatus(id, status),
    onSuccess: (updated) => {
      qc.invalidateQueries({ queryKey: ["history-timetables"] });
      setFeedback({ type: "success", text: `Updated "${updated.name}" status to ${updated.status}.` });
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Status transition failed." });
    },
  });

  const restoreMutation = useMutation({
    mutationFn: ({ id, ver }: { id: number; ver: number }) => timetableApi.restoreVersion(id, ver),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["history-timetables"] });
      qc.invalidateQueries({ queryKey: ["timetable-versions", selectedTt?.id] });
      setFeedback({ type: "success", text: res.message });
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Restore failed." });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Timetable History &amp; Approval Workflow</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage lifecycle transitions (Draft → Under Review → Approved → Published → Archived) and version snapshots.
        </p>
      </div>

      {feedback && <Alert variant={feedback.type}>{feedback.text}</Alert>}

      <Card className="p-5">
        {isLoading ? (
          <Skeleton className="h-48" />
        ) : !data?.items?.length ? (
          <EmptyState
            icon={<History className="h-10 w-10" />}
            title="No saved timetables yet"
            description="Generate and save a timetable in Optimization Studio to start tracking versions."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 px-3">Name</th>
                  <th className="py-2.5 px-3">Algorithm</th>
                  <th className="py-2.5 px-3">Fitness</th>
                  <th className="py-2.5 px-3">Version</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {data.items.map((t) => {
                  const next = NEXT_STATUS[t.status];
                  return (
                    <tr key={t.id}>
                      <td className="py-3 px-3 font-medium">{t.name}</td>
                      <td className="py-3 px-3 uppercase text-xs">{t.algorithm}</td>
                      <td className="py-3 px-3">{t.fitness_score.toFixed(1)}</td>
                      <td className="py-3 px-3">v{t.current_version}</td>
                      <td className="py-3 px-3">
                        <Badge variant={t.status === "published" ? "success" : t.status === "archived" ? "neutral" : "primary"}>
                          {t.status}
                        </Badge>
                      </td>
                      <td className="py-3 px-3 text-right space-x-2">
                        <Button size="sm" variant="outline" onClick={() => setSelectedTt(t)}>
                          Versions
                        </Button>
                        {isAdmin && next && (
                          <Button
                            size="sm"
                            onClick={() => transitionMutation.mutate({ id: t.id, status: next })}
                            disabled={transitionMutation.isPending}
                          >
                            Move to {next.replace("_", " ")}
                          </Button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={Boolean(selectedTt)} onClose={() => setSelectedTt(null)} title={`Versions — ${selectedTt?.name || ""}`}>
        {!versionsData?.versions?.length ? (
          <p className="text-sm text-slate-500">Loading versions...</p>
        ) : (
          <div className="space-y-2.5">
            {versionsData.versions.map((v) => (
              <div key={v.version_number} className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                <div>
                  <p className="text-sm font-semibold">Version {v.version_number}</p>
                  <p className="text-xs text-slate-500">{v.change_summary} • Fitness {v.fitness_score.toFixed(1)}</p>
                </div>
                {isAdmin && selectedTt && v.version_number !== selectedTt.current_version && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => restoreMutation.mutate({ id: selectedTt.id, ver: v.version_number })}
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Restore
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
}
