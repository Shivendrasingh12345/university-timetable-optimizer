import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Upload } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Skeleton } from "@/components/ui";
import { academicApi, ApiError } from "@/services/apiClient";

type EntityKind = "courses" | "faculty" | "classrooms" | "cohorts";

export default function AcademicManagementPage({ entity }: { entity: EntityKind }) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [formState, setFormState] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [previewResult, setPreviewResult] = useState<{
    total_rows: number;
    valid_count: number;
    error_count: number;
    errors: Array<{ row: number; field: string; message: string }>;
  } | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const { data, isLoading } = useQuery<{ items: Array<Record<string, unknown>> }>({
    queryKey: ["academic", entity],
    queryFn: async () => {
      if (entity === "courses") return (await academicApi.listCourses(1, 100)) as unknown as { items: Array<Record<string, unknown>> };
      if (entity === "faculty") return (await academicApi.listFaculty(1, 100)) as unknown as { items: Array<Record<string, unknown>> };
      if (entity === "classrooms") return (await academicApi.listClassrooms(1, 100)) as unknown as { items: Array<Record<string, unknown>> };
      return (await academicApi.listCohorts(1, 100)) as unknown as { items: Array<Record<string, unknown>> };
    },
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      if (entity === "courses") {
        return academicApi.createCourse({
          code: formState.code || "",
          name: formState.name || "",
          credits: Number(formState.credits || 3),
          weekly_sessions: Number(formState.weekly_sessions || 3),
          session_duration_minutes: Number(formState.session_duration_minutes || 60),
          room_type: formState.room_type || "lecture",
        });
      }
      if (entity === "faculty") {
        return academicApi.createFaculty({
          code: formState.code || "",
          name: formState.name || "",
          max_hours_per_week: Number(formState.max_hours_per_week || 18),
        });
      }
      if (entity === "classrooms") {
        return academicApi.createClassroom({
          code: formState.code || "",
          name: formState.name || "",
          capacity: Number(formState.capacity || 60),
          room_type: formState.room_type || "lecture",
          building: formState.building || "Main Block",
        });
      }
      return academicApi.createCohort({
        code: formState.code || "",
        name: formState.name || "",
        student_count: Number(formState.student_count || 60),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["academic", entity] });
      setAddOpen(false);
      setFormState({});
      setFeedback({ type: "success", text: `Created new ${entity.slice(0, -1)} record.` });
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Failed to save record." });
    },
  });

  const deleteCourseMutation = useMutation({
    mutationFn: (id: number) => academicApi.deleteCourse(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["academic", "courses"] }),
  });

  const handleFileChange = async (file: File | null) => {
    setSelectedFile(file);
    setPreviewResult(null);
    if (!file) return;
    try {
      const res = await academicApi.previewImport(entity, file);
      setPreviewResult(res);
    } catch (err) {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Validation preview failed." });
    }
  };

  const handleCommitImport = async () => {
    if (!selectedFile) return;
    try {
      const res = await academicApi.commitImport(entity, selectedFile);
      qc.invalidateQueries({ queryKey: ["academic", entity] });
      setImportOpen(false);
      setSelectedFile(null);
      setPreviewResult(null);
      setFeedback({ type: "success", text: res.message });
    } catch (err) {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Import commit failed." });
    }
  };

  const items = ((data?.items || []) as Array<Record<string, unknown>>).filter((item) =>
    !search.trim()
      ? true
      : JSON.stringify(item).toLowerCase().includes(search.toLowerCase())
  );

  const title = entity.charAt(0).toUpperCase() + entity.slice(1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Manage {title}</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Persistent PostgreSQL academic records with validated CSV and Excel (.xlsx) import.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => setImportOpen(true)}>
            <Upload className="h-4 w-4" /> Import CSV / Excel
          </Button>
          <Button size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Add {title.slice(0, -1)}
          </Button>
        </div>
      </div>

      {feedback && (
        <Alert variant={feedback.type === "success" ? "success" : "error"}>{feedback.text}</Alert>
      )}

      <Card className="p-4">
        <div className="mb-4 max-w-sm">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={`Search ${entity}...`}
          />
        </div>

        {isLoading ? (
          <Skeleton className="h-48" />
        ) : !items.length ? (
          <EmptyState
            title={`No ${entity} found`}
            description={`Add a record manually or import a validated CSV/Excel file.`}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 px-3">Code</th>
                  <th className="py-2.5 px-3">Name</th>
                  <th className="py-2.5 px-3">Details</th>
                  {entity === "courses" && <th className="py-2.5 px-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {items.map((item) => (
                  <tr key={String(item.id)}>
                    <td className="py-2.5 px-3 font-mono font-semibold">{String(item.code)}</td>
                    <td className="py-2.5 px-3">{String(item.name)}</td>
                    <td className="py-2.5 px-3 text-xs text-slate-500">
                      {entity === "courses" && `${item.credits} credits • ${item.weekly_sessions}x ${item.session_duration_minutes}m`}
                      {entity === "faculty" && `Max ${item.max_hours_per_week} hrs/wk`}
                      {entity === "classrooms" && `Capacity ${item.capacity} • ${item.building}`}
                      {entity === "cohorts" && `${item.student_count} students`}
                    </td>
                    {entity === "courses" && (
                      <td className="py-2.5 px-3 text-right">
                        <button
                          onClick={() => deleteCourseMutation.mutate(Number(item.id))}
                          aria-label={`Delete ${String(item.code)}`}
                          className="text-red-500 hover:text-red-700 p-1"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add Modal */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title={`Add ${title.slice(0, -1)}`}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="block text-xs font-medium mb-1">Code</label>
            <Input required value={formState.code || ""} onChange={(e) => setFormState({ ...formState, code: e.target.value })} placeholder="e.g. CS301" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Name</label>
            <Input required value={formState.name || ""} onChange={(e) => setFormState({ ...formState, name: e.target.value })} placeholder="e.g. Operating Systems" />
          </div>
          {entity === "classrooms" && (
            <div>
              <label className="block text-xs font-medium mb-1">Capacity</label>
              <Input type="number" min={1} required value={formState.capacity || "60"} onChange={(e) => setFormState({ ...formState, capacity: e.target.value })} />
            </div>
          )}
          {entity === "cohorts" && (
            <div>
              <label className="block text-xs font-medium mb-1">Student Count</label>
              <Input type="number" min={1} required value={formState.student_count || "60"} onChange={(e) => setFormState({ ...formState, student_count: e.target.value })} />
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? "Saving..." : "Save"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* CSV/Excel Import Modal */}
      <Modal open={importOpen} onClose={() => setImportOpen(false)} title={`Import ${title} (CSV / Excel)`}>
        <div className="space-y-4">
          <input
            type="file"
            accept=".csv,.xlsx"
            onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
            className="block w-full text-sm text-slate-500 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-700"
          />
          {previewResult && (
            <div className="space-y-2 text-sm">
              <div className="flex gap-2">
                <Badge variant="primary">Total: {previewResult.total_rows}</Badge>
                <Badge variant="success">Valid: {previewResult.valid_count}</Badge>
                <Badge variant={previewResult.error_count ? "error" : "neutral"}>
                  Errors: {previewResult.error_count}
                </Badge>
              </div>
              {previewResult.errors.length > 0 && (
                <ul className="max-h-32 overflow-y-auto rounded-lg bg-red-50 dark:bg-red-950/40 p-2.5 text-xs text-red-700 dark:text-red-300 space-y-1">
                  {previewResult.errors.map((err, i) => (
                    <li key={i}>Row {err.row} ({err.field}): {err.message}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setImportOpen(false)}>Cancel</Button>
            <Button onClick={handleCommitImport} disabled={!selectedFile || (previewResult?.valid_count ?? 0) === 0}>
              Commit Valid Rows
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
