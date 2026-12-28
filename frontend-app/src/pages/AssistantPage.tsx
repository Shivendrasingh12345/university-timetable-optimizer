import React, { useState } from "react";
import { Bot, Send, Trash2 } from "lucide-react";
import { Alert, Badge, Button, Card, Input } from "@/components/ui";
import { assistantApi, ApiError } from "@/services/apiClient";
import type { TimetableAssignment } from "@/types/api";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  data?: TimetableAssignment[];
}

const SUGGESTIONS = [
  "Show my Monday timetable",
  "What classes are scheduled on Tuesday?",
  "Show Wednesday lectures",
  "Show Friday schedule",
];

export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Hello! I am the UniOptima AI Timetable Assistant. Ask me about your schedule, classrooms, or day-wise lectures. All answers are grounded in your university's database and respect your role permissions.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setError(null);
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setInput("");
    setLoading(true);

    try {
      const res = await assistantApi.chat(trimmed);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: res.reply, data: res.data },
      ]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Assistant request failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4 max-w-4xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bot className="h-6 w-6 text-blue-600" /> AI Timetable Assistant
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Authenticated, RBAC-scoped, database-grounded scheduling assistant.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => setMessages(messages.slice(0, 1))}
        >
          <Trash2 className="h-4 w-4" /> Clear
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => sendMessage(s)}
            className="rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1 text-xs font-medium text-slate-600 dark:text-slate-300 hover:border-blue-500 hover:text-blue-600"
          >
            {s}
          </button>
        ))}
      </div>

      <Card className="p-4 flex flex-col h-[520px]">
        <div className="flex-1 overflow-y-auto space-y-4 pr-1">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                  m.role === "user"
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100"
                }`}
              >
                <p>{m.text}</p>
                {m.data && m.data.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {m.data.slice(0, 8).map((a, i) => (
                      <div
                        key={i}
                        className="rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 p-2 text-xs flex items-center justify-between gap-2"
                      >
                        <span className="font-semibold">{a.course_code}</span>
                        <span>{a.day} {a.start_time}–{a.end_time}</span>
                        <Badge variant="primary">{a.room_code}</Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && <p className="text-xs text-slate-400">Assistant is checking database records...</p>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="mt-3 flex gap-2 border-t border-slate-200 dark:border-slate-800 pt-3"
        >
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your timetable, rooms, or classes..."
          />
          <Button type="submit" disabled={loading || !input.trim()}>
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </Card>
    </div>
  );
}
