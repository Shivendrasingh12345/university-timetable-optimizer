import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  Lock,
  Redo2,
  RefreshCw,
  Sparkles,
  Undo2,
  UserMinus,
} from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState, Input, Skeleton } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { ApiError, schedulingApi, timetableApi } from "@/services/apiClient";

type Tab = "conflicts" | "leaves" | "reschedule" | "rooms" | "calendar" | "recommendations";

export default function SmartSchedulingCenterPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role === "admin";
  const [tab, setTab] = useState<Tab>("conflicts");
  const [selectedTtId, setSelectedTtId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Leave form state
  const [leaveDate, setLeaveDate] = useState("2026-03-16");
  const [leaveDay, setLeaveDay] = useState("Monday");
  const [leaveReason, setLeaveReason] = useState("");

  // Reschedule analyzer state
  const [disruptionType, setDisruptionType] = useState("faculty_leave");
  const [targetRef, setTargetRef] = useState("F1");
  const [disruptionDay, setDisruptionDay] = useState("Monday");
  const [proposals, setProposals] = useState<
    Array<{ proposal_id: number; disruption_score: number; hard_violations: number; summary: string }>
  >([]);

  const { data: savedList } = useQuery({
    queryKey: ["p3-timetables"],
    queryFn: () => timetableApi.listSaved(1, 20),
  });

  const activeTtId = selectedTtId || savedList?.items?.[0]?.id || null;

  const { data: conflicts, isLoading: loadingConflicts } = useQuery({
    queryKey: ["p3-conflicts", activeTtId],
    queryFn: () => schedulingApi.getConflicts(activeTtId!),
    enabled: Boolean(activeTtId) && tab === "conflicts",
  });

  const { data: leaves } = useQuery({
    queryKey: ["p3-leaves"],
    queryFn: () => schedulingApi.listLeaves(),
    enabled: tab === "leaves",
  });

  const { data: roomAvail } = useQuery({
    queryKey: ["p3-rooms"],
    queryFn: () => schedulingApi.getRoomAvailability(),
    enabled: tab === "rooms",
  });

  const { data: calEvents } = useQuery({
    queryKey: ["p3-calendar"],
    queryFn: () => schedulingApi.listCalendarEvents(),
    enabled: tab === "calendar",
  });

  const { data: recs } = useQuery({
    queryKey: ["p3-recs", activeTtId],
    queryFn: () => schedulingApi.getRecommendations(activeTtId!),
    enabled: Boolean(activeTtId) && tab === "recommendations",
  });

  const submitLeaveMut = useMutation({
    mutationFn: () =>
      schedulingApi.submitLeave({
        faculty_code: user?.faculty_code || "F1",
        leave_date: leaveDate,
        day_of_week: leaveDay,
        is_full_day: true,
        reason: leaveReason || "Personal leave",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p3-leaves"] });
      setLeaveReason("");
      setFeedback({ type: "success", text: "Leave request submitted." });
    },
    onError: (err) => setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Failed to submit leave." }),
  });

  const decideLeaveMut = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: "approved" | "rejected" }) =>
      schedulingApi.decideLeave(id, decision, activeTtId || undefined),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p3-leaves"] });
      setFeedback({ type: "success", text: "Leave decision recorded." });
    },
  });

  const analyzeMut = useMutation({
    mutationFn: () =>
      schedulingApi.analyzeReschedule({
        timetable_id: activeTtId!,
        disruption_type: disruptionType,
        target_ref: targetRef,
        day_of_week: disruptionDay,
      }),
    onSuccess: (res) => {
      setProposals(res.proposals || []);
      setFeedback({ type: "success", text: `Analyzed disruption: ${res.affected_count} affected session(s).` });
    },
    onError: (err) => setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Analysis failed." }),
  });

  const approvePropMut = useMutation({
    mutationFn: (pid: number) => schedulingApi.approveProposal(pid),
    onSuccess: (res) => {
      setFeedback({ type: "success", text: res.message });
      qc.invalidateQueries({ queryKey: ["p3-conflicts", activeTtId] });
    },
    onError: (err) => setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Approval failed." }),
  });

  const tabs: Array<{ id: Tab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "conflicts", label: "Conflict Resolver", icon: AlertTriangle },
    { id: "leaves", label: "Faculty Leaves", icon: UserMinus },
    { id: "reschedule", label: "Auto Rescheduler", icon: RefreshCw },
    { id: "rooms", label: "Room Availability", icon: Building2 },
    { id: "calendar", label: "Academic Calendar", icon: Calendar },
    { id: "recommendations", label: "Recommendations", icon: Sparkles },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Smart Scheduling &amp; Disruption Center</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time conflict resolution, automatic rescheduling, faculty leaves, locks, and academic calendar.
          </p>
        </div>
        {savedList?.items && savedList.items.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Select saved timetable"
              value={activeTtId || ""}
              onChange={(e) => setSelectedTtId(Number(e.target.value))}
              className="h-9 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-xs"
            >
              {savedList.items.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} (v{t.current_version} • {t.status})
                </option>
              ))}
            </select>
            {isAdmin && activeTtId && (
              <>
                <Button size="sm" variant="outline" onClick={() => schedulingApi.undo(activeTtId).then((r) => setFeedback({ type: "success", text: r.message })).catch((e) => setFeedback({ type: "error", text: e.message }))}>
                  <Undo2 className="h-3.5 w-3.5" /> Undo
                </Button>
                <Button size="sm" variant="outline" onClick={() => schedulingApi.redo(activeTtId).then((r) => setFeedback({ type: "success", text: r.message })).catch((e) => setFeedback({ type: "error", text: e.message }))}>
                  <Redo2 className="h-3.5 w-3.5" /> Redo
                </Button>
              </>
            )}
          </div>
        )}
      </div>

      {feedback && <Alert variant={feedback.type}>{feedback.text}</Alert>}

      {/* Tab Bar */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        {tabs.map((t) => (
          <Button key={t.id} size="sm" variant={tab === t.id ? "primary" : "outline"} onClick={() => setTab(t.id)}>
            <t.icon className="h-4 w-4" /> {t.label}
          </Button>
        ))}
      </div>

      {/* Conflicts Tab */}
      {tab === "conflicts" && (
        <Card className="p-5 space-y-4">
          {!activeTtId ? (
            <EmptyState title="No saved timetable selected" description="Save a timetable in Optimization Studio to inspect conflicts." />
          ) : loadingConflicts ? (
            <Skeleton className="h-32" />
          ) : (
            <>
              <div className="flex flex-wrap gap-3">
                <Badge variant={conflicts?.hard_violations ? "error" : "success"}>
                  Hard Violations: {conflicts?.hard_violations ?? 0}
                </Badge>
                <Badge variant="warning">Soft Penalties: {conflicts?.soft_penalties ?? 0}</Badge>
                <Badge variant={conflicts?.can_publish ? "success" : "error"}>
                  {conflicts?.can_publish ? "Ready to Publish" : "Blocked from Publishing"}
                </Badge>
              </div>
              {!conflicts?.conflicts?.length ? (
                <div className="flex items-center gap-2 text-sm text-green-600">
                  <CheckCircle2 className="h-4 w-4" /> Zero hard or soft conflicts detected.
                </div>
              ) : (
                <div className="space-y-3">
                  {conflicts.conflicts.map((c) => (
                    <div key={c.conflict_id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold">{c.conflict_id} • {c.category}</span>
                        <Badge variant={c.severity === "hard" ? "error" : "warning"}>{c.severity}</Badge>
                      </div>
                      <p className="text-sm">{c.explanation}</p>
                      <p className="text-xs text-slate-500">Suggested: {c.suggested_resolutions.join(" | ")}</p>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </Card>
      )}

      {/* Faculty Leaves Tab */}
      {tab === "leaves" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-5 space-y-3">
            <h2 className="text-base font-semibold">Submit Leave Request</h2>
            <Input type="date" value={leaveDate} onChange={(e) => setLeaveDate(e.target.value)} />
            <select value={leaveDay} onChange={(e) => setLeaveDay(e.target.value)} className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm">
              {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"].map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
            <Input value={leaveReason} onChange={(e) => setLeaveReason(e.target.value)} placeholder="Reason for leave..." />
            <Button className="w-full" onClick={() => submitLeaveMut.mutate()} disabled={submitLeaveMut.isPending}>
              Submit Leave
            </Button>
          </Card>

          <Card className="p-5 lg:col-span-2">
            <h2 className="text-base font-semibold mb-3">Leave Requests</h2>
            {!leaves?.items?.length ? (
              <p className="text-sm text-slate-500">No leave requests recorded.</p>
            ) : (
              <div className="divide-y divide-slate-200 dark:divide-slate-800">
                {leaves.items.map((l) => (
                  <div key={l.id} className="py-3 flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold">{l.faculty_code} — {l.leave_date} ({l.day_of_week})</p>
                      <p className="text-xs text-slate-500">{l.reason} • Resolution: {l.resolution_status}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={l.status === "approved" ? "success" : l.status === "rejected" ? "error" : "warning"}>{l.status}</Badge>
                      {isAdmin && l.status === "pending" && (
                        <>
                          <Button size="sm" onClick={() => decideLeaveMut.mutate({ id: l.id, decision: "approved" })}>Approve</Button>
                          <Button size="sm" variant="outline" onClick={() => decideLeaveMut.mutate({ id: l.id, decision: "rejected" })}>Reject</Button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Auto Rescheduler Tab */}
      {tab === "reschedule" && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">Automatic Disruption Rescheduler</h2>
          <div className="grid sm:grid-cols-4 gap-3">
            <select value={disruptionType} onChange={(e) => setDisruptionType(e.target.value)} className="h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm">
              <option value="faculty_leave">Faculty Leave</option>
              <option value="room_unavailable">Room Unavailable</option>
              <option value="holiday">University Holiday</option>
            </select>
            <Input value={targetRef} onChange={(e) => setTargetRef(e.target.value)} placeholder="Target (e.g. F1 or R101)" />
            <select value={disruptionDay} onChange={(e) => setDisruptionDay(e.target.value)} className="h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 text-sm">
              {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"].map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
            <Button onClick={() => analyzeMut.mutate()} disabled={!activeTtId || analyzeMut.isPending}>
              Analyze &amp; Propose
            </Button>
          </div>
          {proposals.length > 0 && (
            <div className="space-y-3 pt-2">
              {proposals.map((p) => (
                <div key={p.proposal_id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold">Proposal #{p.proposal_id} — Disruption {p.disruption_score}</p>
                    <p className="text-xs text-slate-500">{p.summary}</p>
                  </div>
                  {isAdmin && (
                    <Button size="sm" onClick={() => approvePropMut.mutate(p.proposal_id)} disabled={approvePropMut.isPending}>
                      Approve &amp; Apply
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Room Availability Tab */}
      {tab === "rooms" && (
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Real-Time Classroom &amp; Lab Availability</h2>
          {!roomAvail?.rooms?.length ? (
            <p className="text-sm text-slate-500">No classrooms in database yet.</p>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {roomAvail.rooms.map((r) => (
                <div key={r.room_code} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold">{r.room_code} — {r.room_name}</p>
                    <p className="text-xs text-slate-500">Cap {r.capacity} • {r.building}</p>
                  </div>
                  <Badge variant={r.status === "available" ? "success" : "warning"}>{r.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Academic Calendar Tab */}
      {tab === "calendar" && (
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Academic Calendar Events &amp; Holidays</h2>
          {!calEvents?.items?.length ? (
            <p className="text-sm text-slate-500">No calendar events configured yet.</p>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-800">
              {calEvents.items.map((e) => (
                <div key={e.id} className="py-3 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold">{e.title}</p>
                    <p className="text-xs text-slate-500">{e.event_date} ({e.day_of_week})</p>
                  </div>
                  <Badge variant={e.blocks_classes ? "error" : "primary"}>{e.event_type}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Smart Recommendations Tab */}
      {tab === "recommendations" && (
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Smart Scheduling Recommendations</h2>
          {!recs?.recommendations?.length ? (
            <p className="text-sm text-slate-500">No optimization recommendations flagged for this timetable.</p>
          ) : (
            <div className="space-y-3">
              {recs.recommendations.map((r, i) => (
                <div key={i} className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold">{r.problem}</span>
                    <Badge variant="teal">{r.category}</Badge>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{r.proposed_action}</p>
                  <p className="text-xs text-slate-500">{r.estimated_improvement} ({r.measured_status})</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
