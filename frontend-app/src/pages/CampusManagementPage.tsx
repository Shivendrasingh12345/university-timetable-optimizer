import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Calendar, CreditCard, Download, GraduationCap, LifeBuoy, Megaphone } from "lucide-react";
import { Alert, Badge, Button, Card, Input } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { ApiError, campusApi } from "@/services/apiClient";

type CampusTab = "exams" | "bookings" | "announcements" | "subscription" | "support";

export default function CampusManagementPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role === "admin";
  const [tab, setTab] = useState<CampusTab>("exams");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Forms
  const [examName, setExamName] = useState("");
  const [bookingRoom, setBookingRoom] = useState("R101");
  const [bookingPurpose, setBookingPurpose] = useState("");
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [ticketSubj, setTicketSubj] = useState("");

  const { data: exams } = useQuery({ queryKey: ["p5-exams"], queryFn: () => campusApi.listExamSessions(), enabled: tab === "exams" });
  const { data: bookings } = useQuery({ queryKey: ["p5-bookings"], queryFn: () => campusApi.listBookings(), enabled: tab === "bookings" });
  const { data: anns } = useQuery({ queryKey: ["p5-anns"], queryFn: () => campusApi.listAnnouncements(), enabled: tab === "announcements" });
  const { data: sub } = useQuery({ queryKey: ["p5-sub"], queryFn: () => campusApi.getSubscription(), enabled: tab === "subscription" });
  const { data: tickets } = useQuery({ queryKey: ["p5-tickets"], queryFn: () => campusApi.listTickets(), enabled: tab === "support" });

  const examMut = useMutation({
    mutationFn: () =>
      campusApi.createExamSession({
        name: examName,
        exam_type: "end_semester",
        exam_date: "2026-05-15",
        start_time: "09:30",
        end_time: "12:30",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p5-exams"] });
      setExamName("");
      setFeedback({ type: "success", text: "Examination session created." });
    },
    onError: (e) => setFeedback({ type: "error", text: e instanceof ApiError ? e.message : "Failed." }),
  });

  const bookMut = useMutation({
    mutationFn: () =>
      campusApi.createBooking({
        room_code: bookingRoom,
        booking_date: "2026-04-02",
        start_time: "14:00",
        end_time: "16:00",
        purpose: bookingPurpose || "Department Seminar",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p5-bookings"] });
      setBookingPurpose("");
      setFeedback({ type: "success", text: "Resource booking requested." });
    },
    onError: (e) => setFeedback({ type: "error", text: e instanceof ApiError ? e.message : "Booking conflict." }),
  });

  const annMut = useMutation({
    mutationFn: () => campusApi.createAnnouncement({ title: annTitle, body: annBody || annTitle, audience: "all" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p5-anns"] });
      setAnnTitle("");
      setAnnBody("");
      setFeedback({ type: "success", text: "Announcement published." });
    },
  });

  const ticketMut = useMutation({
    mutationFn: () => campusApi.createTicket({ subject: ticketSubj, description: ticketSubj, category: "general", priority: "normal" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["p5-tickets"] });
      setTicketSubj("");
      setFeedback({ type: "success", text: "Support ticket submitted." });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Campus Operations &amp; SaaS Hub</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Examinations, resource bookings, announcements, ICS calendar export, subscriptions, and support.
          </p>
        </div>
        <a href="/api/v1/campus/calendar/export.ics">
          <Button size="sm" variant="outline"><Download className="h-4 w-4" /> Export ICS Calendar</Button>
        </a>
      </div>

      {feedback && <Alert variant={feedback.type}>{feedback.text}</Alert>}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        <Button size="sm" variant={tab === "exams" ? "primary" : "outline"} onClick={() => setTab("exams")}><GraduationCap className="h-4 w-4" /> Exams</Button>
        <Button size="sm" variant={tab === "bookings" ? "primary" : "outline"} onClick={() => setTab("bookings")}><Building2 className="h-4 w-4" /> Bookings</Button>
        <Button size="sm" variant={tab === "announcements" ? "primary" : "outline"} onClick={() => setTab("announcements")}><Megaphone className="h-4 w-4" /> Announcements</Button>
        <Button size="sm" variant={tab === "subscription" ? "primary" : "outline"} onClick={() => setTab("subscription")}><CreditCard className="h-4 w-4" /> Subscription</Button>
        <Button size="sm" variant={tab === "support" ? "primary" : "outline"} onClick={() => setTab("support")}><LifeBuoy className="h-4 w-4" /> Support</Button>
      </div>

      {tab === "exams" && (
        <Card className="p-5 space-y-4">
          {isAdmin && (
            <form onSubmit={(e) => { e.preventDefault(); if (examName.trim()) examMut.mutate(); }} className="flex gap-2">
              <Input value={examName} onChange={(e) => setExamName(e.target.value)} placeholder="New exam session name (e.g. End-Sem May 2026)..." />
              <Button type="submit">Create Exam</Button>
            </form>
          )}
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {exams?.items?.map((e) => (
              <div key={e.id} className="py-3 flex justify-between items-center">
                <div>
                  <p className="text-sm font-semibold">{e.name}</p>
                  <p className="text-xs text-slate-500">{e.exam_date} • {e.start_time}–{e.end_time}</p>
                </div>
                <Badge variant="primary">{e.status}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "bookings" && (
        <Card className="p-5 space-y-4">
          <form onSubmit={(e) => { e.preventDefault(); bookMut.mutate(); }} className="grid sm:grid-cols-3 gap-2">
            <Input value={bookingRoom} onChange={(e) => setBookingRoom(e.target.value)} placeholder="Room code (R101)" />
            <Input value={bookingPurpose} onChange={(e) => setBookingPurpose(e.target.value)} placeholder="Purpose..." />
            <Button type="submit">Request Booking</Button>
          </form>
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {bookings?.items?.map((b) => (
              <div key={b.id} className="py-3 flex justify-between items-center">
                <div>
                  <p className="text-sm font-semibold">{b.room_code} — {b.purpose}</p>
                  <p className="text-xs text-slate-500">{b.booking_date} • {b.start_time}–{b.end_time}</p>
                </div>
                <Badge variant={b.status === "approved" ? "success" : "warning"}>{b.status}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "announcements" && (
        <Card className="p-5 space-y-4">
          {isAdmin && (
            <form onSubmit={(e) => { e.preventDefault(); if (annTitle.trim()) annMut.mutate(); }} className="flex gap-2">
              <Input value={annTitle} onChange={(e) => setAnnTitle(e.target.value)} placeholder="Announcement title..." />
              <Button type="submit">Publish</Button>
            </form>
          )}
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {anns?.items?.map((a) => (
              <div key={a.id} className="py-3">
                <p className="text-sm font-semibold">{a.title}</p>
                <p className="text-xs text-slate-500">{a.body}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "subscription" && sub && (
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">{sub.plan_name}</h2>
            <Badge variant="success">{sub.plan_code.toUpperCase()}</Badge>
          </div>
          <p className="text-xs text-slate-500">Limits: up to {sub.max_courses} courses &amp; {sub.max_users} users.</p>
          <div className="flex flex-wrap gap-1.5">
            {sub.features.map((f) => <Badge key={f} variant="primary">{f}</Badge>)}
          </div>
        </Card>
      )}

      {tab === "support" && (
        <Card className="p-5 space-y-4">
          <form onSubmit={(e) => { e.preventDefault(); if (ticketSubj.trim()) ticketMut.mutate(); }} className="flex gap-2">
            <Input value={ticketSubj} onChange={(e) => setTicketSubj(e.target.value)} placeholder="Describe your support request..." />
            <Button type="submit">Submit Ticket</Button>
          </form>
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {tickets?.items?.map((t) => (
              <div key={t.id} className="py-3 flex justify-between items-center">
                <span className="text-sm font-medium">{t.subject}</span>
                <Badge variant="primary">{t.status}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
