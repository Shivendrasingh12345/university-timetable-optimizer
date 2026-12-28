import type {
  AssistantChatResponse,
  AuditLogItem,
  AuthResponse,
  ClassroomItem,
  CohortItem,
  CourseItem,
  FacultyItem,
  OptimizationJob,
  PaginatedResponse,
  SavedTimetable,
  TimetableVersion,
  UserProfile,
} from "@/types/api";

const TOKEN_KEY = "unioptima_access_token";
const REFRESH_KEY = "unioptima_refresh_token";
const USER_KEY = "unioptima_user";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function getStoredUser(): UserProfile | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as UserProfile) : null;
  } catch {
    return null;
  }
}

export function persistSession(auth: AuthResponse): void {
  localStorage.setItem(TOKEN_KEY, auth.access_token);
  localStorage.setItem(REFRESH_KEY, auth.refresh_token);
  localStorage.setItem(USER_KEY, JSON.stringify(auth.user));
}

export function clearSessionStorage(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

let onUnauthorizedCallback: (() => void) | null = null;
export function setUnauthorizedHandler(cb: () => void): void {
  onUnauthorizedCallback = cb;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(path, { ...options, headers });
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!res.ok) {
    if (res.status === 401 && token && onUnauthorizedCallback) {
      clearSessionStorage();
      onUnauthorizedCallback();
    }
    const msg =
      (data && typeof data === "object" && "detail" in data
        ? typeof (data as { detail: unknown }).detail === "string"
          ? (data as { detail: string }).detail
          : JSON.stringify((data as { detail: unknown }).detail)
        : null) || `Request failed (${res.status})`;
    throw new ApiError(res.status, msg, data);
  }

  return data as T;
}

export const authApi = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: "student" | "faculty";
    faculty_code?: string;
    cohort_code?: string;
  }) =>
    request<{ message: string; user: UserProfile }>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request<{ user: UserProfile }>("/api/v1/auth/me"),
  logout: () =>
    request<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: localStorage.getItem(REFRESH_KEY) }),
    }),
  changePassword: (current_password: string, new_password: string) =>
    request<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),
  requestPasswordReset: (email: string) =>
    request<{ message: string; reset_token?: string }>("/api/v1/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  confirmPasswordReset: (token: string, new_password: string) =>
    request<{ message: string }>("/api/v1/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
};

export const academicApi = {
  listCourses: (page = 1, pageSize = 25) =>
    request<PaginatedResponse<CourseItem>>(`/api/v1/courses?page=${page}&page_size=${pageSize}`),
  createCourse: (payload: {
    code: string;
    name: string;
    credits: number;
    weekly_sessions: number;
    session_duration_minutes: number;
    room_type: string;
  }) => request<{ id: number; code: string; name: string }>("/api/v1/courses", { method: "POST", body: JSON.stringify(payload) }),
  deleteCourse: (id: number) => request<{ message: string }>(`/api/v1/courses/${id}`, { method: "DELETE" }),

  listFaculty: (page = 1, pageSize = 25) =>
    request<PaginatedResponse<FacultyItem>>(`/api/v1/faculty?page=${page}&page_size=${pageSize}`),
  createFaculty: (payload: { code: string; name: string; email?: string; max_hours_per_week: number }) =>
    request<{ id: number; code: string; name: string }>("/api/v1/faculty", { method: "POST", body: JSON.stringify(payload) }),

  listClassrooms: (page = 1, pageSize = 25) =>
    request<PaginatedResponse<ClassroomItem>>(`/api/v1/classrooms?page=${page}&page_size=${pageSize}`),
  createClassroom: (payload: { code: string; name: string; capacity: number; room_type: string; building: string }) =>
    request<{ id: number; code: string; name: string }>("/api/v1/classrooms", { method: "POST", body: JSON.stringify(payload) }),

  listCohorts: (page = 1, pageSize = 25) =>
    request<PaginatedResponse<CohortItem>>(`/api/v1/cohorts?page=${page}&page_size=${pageSize}`),
  createCohort: (payload: { code: string; name: string; student_count: number }) =>
    request<{ id: number; code: string; name: string }>("/api/v1/cohorts", { method: "POST", body: JSON.stringify(payload) }),

  previewImport: (entityType: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{
      entity_type: string;
      total_rows: number;
      valid_count: number;
      error_count: number;
      errors: Array<{ row: number; field: string; message: string }>;
      preview: Record<string, unknown>[];
    }>(`/api/v1/imports/${entityType}/preview`, { method: "POST", body: fd });
  },
  commitImport: (entityType: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{ message: string; saved: number; error_count: number }>(
      `/api/v1/imports/${entityType}/commit`,
      { method: "POST", body: fd }
    );
  },
};

export const timetableApi = {
  // Legacy /api endpoints for live Greedy, GA, Analytics, Exports
  getLiveData: (dataset?: string) =>
    request<Record<string, unknown>>(`/api/data${dataset ? `?dataset=${encodeURIComponent(dataset)}` : ""}`),
  listDatasets: () => request<{ datasets: string[]; active: string }>("/api/datasets"),
  runGreedy: (dataset?: string) =>
    request<Record<string, unknown>>("/api/generate/baseline", {
      method: "POST",
      body: JSON.stringify({ dataset: dataset || undefined }),
    }),
  runGenetic: (params: {
    dataset?: string;
    population_size?: number;
    generations?: number;
    mutation_rate?: number;
    crossover_rate?: number;
    seed?: number;
  }) =>
    request<Record<string, unknown>>("/api/generate/genetic", {
      method: "POST",
      body: JSON.stringify(params),
    }),
  getFilteredTimetable: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    return request<Record<string, unknown>>(`/api/timetable?${qs.toString()}`);
  },
  getAnalyticsOverview: () => request<Record<string, unknown>>("/api/analytics/overview"),
  getFacultyWorkload: () => request<Record<string, unknown>>("/api/analytics/faculty-workload"),
  getRoomUtilization: () => request<Record<string, unknown>>("/api/analytics/room-utilization"),
  getConflicts: () => request<Record<string, unknown>>("/api/analytics/conflicts"),
  getGreedyVsGa: () => request<Record<string, unknown>>("/api/analytics/greedy-vs-ga"),

  // Phase 1 /api/v1 persistent timetables, lifecycle & versions
  listSaved: (page = 1, pageSize = 20) =>
    request<PaginatedResponse<SavedTimetable>>(`/api/v1/timetables?page=${page}&page_size=${pageSize}`),
  getSaved: (id: number) => request<SavedTimetable>(`/api/v1/timetables/${id}`),
  saveTimetable: (payload: {
    name: string;
    algorithm: string;
    fitness_score: number;
    hard_violations: number;
    soft_penalties: number;
    assignments: Record<string, unknown>[];
  }) => request<SavedTimetable>("/api/v1/timetables", { method: "POST", body: JSON.stringify(payload) }),
  transitionStatus: (id: number, status: string) =>
    request<SavedTimetable>(`/api/v1/timetables/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  listVersions: (id: number) =>
    request<{ timetable_id: number; current_version: number; versions: TimetableVersion[] }>(
      `/api/v1/timetables/${id}/versions`
    ),
  compareVersions: (id: number, v1: number, v2: number) =>
    request<{
      added: string[];
      removed: string[];
      unchanged_count: number;
      v1: { version_number: number; fitness_score: number; hard_violations: number };
      v2: { version_number: number; fitness_score: number; hard_violations: number };
    }>(`/api/v1/timetables/${id}/versions/compare?v1=${v1}&v2=${v2}`),
  restoreVersion: (id: number, versionNumber: number) =>
    request<{ message: string; current_version: number }>(
      `/api/v1/timetables/${id}/versions/${versionNumber}/restore`,
      { method: "POST" }
    ),

  // Async optimization jobs & audit logs
  submitJob: (payload: {
    algorithm: "greedy" | "ga";
    timetable_name: string;
    population_size?: number;
    generations?: number;
    mutation_rate?: number;
    crossover_rate?: number;
    seed?: number;
  }) => request<{ job_id: number; status: string }>("/api/v1/jobs/optimize", { method: "POST", body: JSON.stringify(payload) }),
  listJobs: () => request<{ items: OptimizationJob[] }>("/api/v1/jobs"),
  listAuditLogs: (page = 1, pageSize = 50) =>
    request<PaginatedResponse<AuditLogItem>>(`/api/v1/audit-logs?page=${page}&page_size=${pageSize}`),
};

export const assistantApi = {
  chat: (message: string, timetable_id?: number) =>
    request<AssistantChatResponse>("/api/v1/assistant/chat", {
      method: "POST",
      body: JSON.stringify({ message, timetable_id }),
    }),
};


export const schedulingApi = {
  editAssignment: (
    timetableId: number,
    assignmentId: number,
    payload: { day?: string; start_time?: string; end_time?: string; room_code?: string; faculty_code?: string; expected_version?: number }
  ) =>
    request<{ message: string; assignment_id: number }>(`/api/v1/scheduling/timetables/${timetableId}/assignments/${assignmentId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  undo: (timetableId: number) =>
    request<{ message: string }>(`/api/v1/scheduling/timetables/${timetableId}/undo`, { method: "POST" }),
  redo: (timetableId: number) =>
    request<{ message: string }>(`/api/v1/scheduling/timetables/${timetableId}/redo`, { method: "POST" }),
  createLock: (payload: { timetable_id: number; lock_type: string; target_id: string; reason?: string }) =>
    request<{ id: number }>("/api/v1/scheduling/locks", { method: "POST", body: JSON.stringify(payload) }),
  listLocks: (timetableId: number) =>
    request<{ items: Array<{ id: number; lock_type: string; target_id: string; reason: string }> }>(`/api/v1/scheduling/locks/${timetableId}`),
  getConflicts: (timetableId: number) =>
    request<{
      total_conflicts: number;
      hard_violations: number;
      soft_penalties: number;
      can_publish: boolean;
      conflicts: Array<{
        conflict_id: string;
        category: string;
        severity: string;
        explanation: string;
        suggested_resolutions: string[];
      }>;
    }>(`/api/v1/scheduling/conflicts/${timetableId}`),
  getRecommendations: (timetableId: number) =>
    request<{
      recommendations: Array<{
        category: string;
        problem: string;
        proposed_action: string;
        estimated_improvement: string;
        measured_status: string;
      }>;
    }>(`/api/v1/scheduling/recommendations/${timetableId}`),
  listLeaves: () =>
    request<{
      items: Array<{
        id: number;
        faculty_code: string;
        leave_date: string;
        day_of_week: string;
        reason: string;
        status: string;
        resolution_status: string;
      }>;
    }>("/api/v1/scheduling/leaves"),
  submitLeave: (payload: { faculty_code?: string; leave_date: string; day_of_week: string; is_full_day: boolean; reason: string }) =>
    request<{ id: number; status: string }>("/api/v1/scheduling/leaves", { method: "POST", body: JSON.stringify(payload) }),
  decideLeave: (leaveId: number, decision: "approved" | "rejected", timetableId?: number) =>
    request<{ id: number; status: string; resolution_status: string }>(`/api/v1/scheduling/leaves/${leaveId}/decision`, {
      method: "PATCH",
      body: JSON.stringify({ decision, timetable_id: timetableId }),
    }),
  getRoomAvailability: () =>
    request<{
      rooms: Array<{ room_code: string; room_name: string; capacity: number; is_lab: boolean; building: string; status: string }>;
    }>("/api/v1/scheduling/resources/availability"),
  analyzeReschedule: (payload: {
    timetable_id: number;
    disruption_type: string;
    target_ref: string;
    day_of_week: string;
    reason?: string;
  }) =>
    request<{
      request_id: number;
      affected_count: number;
      proposals: Array<{ proposal_id: number; disruption_score: number; hard_violations: number; summary: string }>;
    }>("/api/v1/scheduling/reschedule/analyze", { method: "POST", body: JSON.stringify(payload) }),
  approveProposal: (proposalId: number) =>
    request<{ message: string; current_version: number }>(`/api/v1/scheduling/reschedule/proposals/${proposalId}/approve`, {
      method: "POST",
    }),
  listCalendarEvents: () =>
    request<{ items: Array<{ id: number; title: string; event_type: string; event_date: string; day_of_week: string; blocks_classes: boolean }> }>(
      "/api/v1/scheduling/calendar/events"
    ),
  createCalendarEvent: (payload: { title: string; event_type: string; event_date: string; day_of_week: string; blocks_classes: boolean }) =>
    request<{ id: number }>("/api/v1/scheduling/calendar/events", { method: "POST", body: JSON.stringify(payload) }),
};


export const phase4AiApi = {
  multiAgentChat: (message: string, timetable_id?: number) =>
    request<{
      blocked: boolean;
      intent: string;
      reply: string;
      agents_invoked: string[];
      execution_trace: Array<{ step: number; agent: string; status: string }>;
      requires_human_approval: boolean;
      execution_time_ms: number;
      data?: Record<string, unknown>;
    }>("/api/v1/ai/agents/chat", { method: "POST", body: JSON.stringify({ message, timetable_id }) }),
  recommendAlgorithm: (num_courses: number, num_rooms: number, num_locked = 0) =>
    request<{ recommended_algorithm: string; reason: string; suggested_config: Record<string, number> }>(
      `/api/v1/ai/optimize/recommend?num_courses=${num_courses}&num_rooms=${num_rooms}&num_locked=${num_locked}`
    ),
  runWhatIf: (payload: { timetable_id: number; name: string; scenario_type: string; parameters: Record<string, unknown> }) =>
    request<{
      scenario_id: number;
      is_hypothetical_estimate: boolean;
      affected_classes_count: number;
      summary: string;
      disruption_score?: number;
    }>("/api/v1/ai/simulate/what-if", { method: "POST", body: JSON.stringify(payload) }),
  searchKnowledge: (q: string) =>
    request<{ query: string; results: Array<{ document_id: number; title: string; category: string; relevance_score: number; excerpt: string }> }>(
      `/api/v1/ai/knowledge/search?q=${encodeURIComponent(q)}`
    ),
  addKnowledgeDoc: (payload: { title: string; category: string; content: string }) =>
    request<{ id: number; title: string }>("/api/v1/ai/knowledge/documents", { method: "POST", body: JSON.stringify(payload) }),
  checkSymbolicRules: (timetableId: number) =>
    request<{ rules_checked: number; all_hard_rules_satisfied: boolean; triggered_rules: Array<{ rule_id: string; detail: string }> }>(
      `/api/v1/ai/symbolic-rules/${timetableId}`
    ),
};


export const campusApi = {
  listExamSessions: () =>
    request<{ items: Array<{ id: number; name: string; exam_type: string; exam_date: string; start_time: string; end_time: string; status: string }> }>(
      "/api/v1/campus/exams/sessions"
    ),
  createExamSession: (payload: { name: string; exam_type: string; exam_date: string; start_time: string; end_time: string }) =>
    request<{ id: number; name: string }>("/api/v1/campus/exams/sessions", { method: "POST", body: JSON.stringify(payload) }),
  listBookings: () =>
    request<{ items: Array<{ id: number; room_code: string; booking_date: string; start_time: string; end_time: string; purpose: string; status: string }> }>(
      "/api/v1/campus/bookings"
    ),
  createBooking: (payload: { room_code: string; booking_date: string; start_time: string; end_time: string; purpose: string }) =>
    request<{ id: number; status: string }>("/api/v1/campus/bookings", { method: "POST", body: JSON.stringify(payload) }),
  listAnnouncements: () =>
    request<{ items: Array<{ id: number; title: string; body: string; audience: string; created_at: string | null }> }>(
      "/api/v1/campus/announcements"
    ),
  createAnnouncement: (payload: { title: string; body: string; audience: string }) =>
    request<{ id: number }>("/api/v1/campus/announcements", { method: "POST", body: JSON.stringify(payload) }),
  getSubscription: () =>
    request<{ plan_code: string; plan_name: string; max_courses: number; max_users: number; features: string[] }>(
      "/api/v1/campus/subscription"
    ),
  listTickets: () =>
    request<{ items: Array<{ id: number; subject: string; category: string; priority: string; status: string }> }>(
      "/api/v1/campus/support/tickets"
    ),
  createTicket: (payload: { subject: string; description: string; category: string; priority: string }) =>
    request<{ id: number }>("/api/v1/campus/support/tickets", { method: "POST", body: JSON.stringify(payload) }),
};
