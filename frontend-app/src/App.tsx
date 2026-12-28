import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import AppLayout from "@/layouts/AppLayout";
import { Skeleton } from "@/components/ui";
import type { UserRole } from "@/types/api";

const LandingPage = lazy(() => import("@/pages/LandingPage"));
const LoginPage = lazy(() => import("@/pages/LoginPage"));
const ForgotPasswordPage = lazy(() => import("@/pages/ForgotPasswordPage"));
const AdminDashboard = lazy(() => import("@/pages/AdminDashboard"));
const FacultyPortal = lazy(() => import("@/pages/FacultyPortal"));
const StudentPortal = lazy(() => import("@/pages/StudentPortal"));
const SmartTimetablePage = lazy(() => import("@/pages/SmartTimetablePage"));
const AcademicManagementPage = lazy(() => import("@/pages/AcademicManagementPage"));
const OptimizationStudioPage = lazy(() => import("@/pages/OptimizationStudioPage"));
const AnalyticsPage = lazy(() => import("@/pages/AnalyticsPage"));
const AssistantPage = lazy(() => import("@/pages/AssistantPage"));
const HistoryPage = lazy(() => import("@/pages/HistoryPage"));
const SmartSchedulingCenterPage = lazy(() => import("@/pages/SmartSchedulingCenterPage"));
const AIStudioPage = lazy(() => import("@/pages/AIStudioPage"));
const CampusManagementPage = lazy(() => import("@/pages/CampusManagementPage"));
const NotificationsPage = lazy(() => import("@/pages/NotificationsPage"));
const SettingsPage = lazy(() => import("@/pages/SettingsPage"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}) {
  const { user, isAuthenticated, isLoading } = useAuth();
  if (isLoading) return <div className="p-8"><Skeleton className="h-40" /></div>;
  if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const fallback =
      user.role === "admin"
        ? "/app/dashboard"
        : user.role === "faculty"
        ? "/app/faculty-portal"
        : "/app/student-portal";
    return <Navigate to={fallback} replace />;
  }
  return <>{children}</>;
}

function RoleHomeRedirect() {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "admin") return <Navigate to="/app/dashboard" replace />;
  if (user.role === "faculty") return <Navigate to="/app/faculty-portal" replace />;
  return <Navigate to="/app/student-portal" replace />;
}

export default function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <BrowserRouter>
            <Suspense fallback={<div className="p-8"><Skeleton className="h-64" /></div>}>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />

                <Route
                  path="/app"
                  element={
                    <ProtectedRoute>
                      <AppLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route index element={<RoleHomeRedirect />} />
                  <Route path="dashboard" element={<ProtectedRoute allowedRoles={["admin"]}><AdminDashboard /></ProtectedRoute>} />
                  <Route path="faculty-portal" element={<ProtectedRoute allowedRoles={["faculty", "admin"]}><FacultyPortal /></ProtectedRoute>} />
                  <Route path="student-portal" element={<ProtectedRoute allowedRoles={["student", "admin"]}><StudentPortal /></ProtectedRoute>} />
                  <Route path="timetable" element={<SmartTimetablePage />} />
                  <Route path="analytics" element={<ProtectedRoute allowedRoles={["admin", "faculty"]}><AnalyticsPage /></ProtectedRoute>} />
                  <Route path="academic/courses" element={<ProtectedRoute allowedRoles={["admin"]}><AcademicManagementPage entity="courses" /></ProtectedRoute>} />
                  <Route path="academic/faculty" element={<ProtectedRoute allowedRoles={["admin"]}><AcademicManagementPage entity="faculty" /></ProtectedRoute>} />
                  <Route path="academic/classrooms" element={<ProtectedRoute allowedRoles={["admin"]}><AcademicManagementPage entity="classrooms" /></ProtectedRoute>} />
                  <Route path="academic/cohorts" element={<ProtectedRoute allowedRoles={["admin"]}><AcademicManagementPage entity="cohorts" /></ProtectedRoute>} />
                  <Route path="optimization" element={<ProtectedRoute allowedRoles={["admin"]}><OptimizationStudioPage /></ProtectedRoute>} />
                  <Route path="smart-scheduling" element={<ProtectedRoute allowedRoles={["admin", "faculty"]}><SmartSchedulingCenterPage /></ProtectedRoute>} />
                  <Route path="ai-studio" element={<ProtectedRoute allowedRoles={["admin", "faculty"]}><AIStudioPage /></ProtectedRoute>} />
                  <Route path="campus" element={<CampusManagementPage />} />
                  <Route path="assistant" element={<AssistantPage />} />
                  <Route path="history" element={<ProtectedRoute allowedRoles={["admin", "faculty"]}><HistoryPage /></ProtectedRoute>} />
                  <Route path="notifications" element={<NotificationsPage />} />
                  <Route path="settings" element={<SettingsPage />} />
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </BrowserRouter>
        </AuthProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
