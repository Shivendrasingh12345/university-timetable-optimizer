export type UserRole = "admin" | "faculty" | "student";

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  university_id: number;
  faculty_code?: string | null;
  cohort_code?: string | null;
  is_active: boolean;
  created_at?: string | null;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface TimetableAssignment {
  id?: number;
  assignment_id?: string;
  course_code: string;
  course_id?: string;
  course_name: string;
  faculty_code: string;
  faculty_id?: string;
  faculty_name?: string;
  room_code: string;
  room_id?: string;
  room_name?: string;
  cohort_code: string;
  cohort_id?: string;
  cohort_name?: string;
  day: string;
  start_time: string;
  end_time: string;
  slot_code?: string;
  requires_lab?: boolean;
  is_locked?: boolean;
}

export interface SavedTimetable {
  id: number;
  university_id: number;
  semester_id?: number | null;
  name: string;
  status: "draft" | "under_review" | "approved" | "published" | "archived";
  algorithm: string;
  fitness_score: number;
  hard_violations: number;
  soft_penalties: number;
  current_version: number;
  optimization_params: Record<string, unknown>;
  created_by?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
  assignments?: TimetableAssignment[];
}

export interface TimetableVersion {
  version_number: number;
  change_summary: string;
  fitness_score: number;
  hard_violations: number;
  assignment_count: number;
  created_by?: number | null;
  created_at?: string | null;
}

export interface PaginatedResponse<T> {
  page: number;
  page_size: number;
  total: number;
  items: T[];
}

export interface CourseItem {
  id: number;
  code: string;
  name: string;
  credits: number;
  weekly_sessions: number;
  session_duration_minutes: number;
  requires_lab: boolean;
  consecutive_sessions: number;
}

export interface FacultyItem {
  id: number;
  code: string;
  name: string;
  email?: string | null;
  max_hours_per_week: number;
  max_consecutive_classes: number;
}

export interface ClassroomItem {
  id: number;
  code: string;
  name: string;
  room_type?: string;
  capacity: number;
  building: string;
}

export interface CohortItem {
  id: number;
  code: string;
  name: string;
  student_count: number;
}

export interface OptimizationJob {
  id: string | number;
  algorithm: string;
  status: "queued" | "running" | "completed" | "failed";
  progress?: number;
  result_timetable_id?: number | null;
  result_summary?: Record<string, unknown> | null;
  error_message?: string | null;
  created_at?: string | null;
  completed_at?: string | null;
}

export interface AuditLogItem {
  id: number;
  user_id?: number | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  details: Record<string, unknown>;
  created_at?: string | null;
}

export interface AssistantChatResponse {
  reply: string;
  role: string;
  timetable_id?: number;
  can_modify: boolean;
  data: TimetableAssignment[];
}
