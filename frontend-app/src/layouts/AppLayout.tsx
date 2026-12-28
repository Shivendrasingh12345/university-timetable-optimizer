import React, { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Cpu,
  GraduationCap,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { Badge, cn } from "@/components/ui";
import type { UserRole } from "@/types/api";

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: UserRole[];
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    title: "OVERVIEW",
    items: [
      { label: "Dashboard", to: "/app/dashboard", icon: LayoutDashboard, roles: ["admin"] },
      { label: "Faculty Portal", to: "/app/faculty-portal", icon: LayoutDashboard, roles: ["faculty"] },
      { label: "Student Portal", to: "/app/student-portal", icon: GraduationCap, roles: ["student"] },
      { label: "Smart Timetable", to: "/app/timetable", icon: CalendarDays, roles: ["admin", "faculty", "student"] },
      { label: "Analytics", to: "/app/analytics", icon: BarChart3, roles: ["admin", "faculty"] },
    ],
  },
  {
    title: "ACADEMIC MANAGEMENT",
    items: [
      { label: "Courses", to: "/app/academic/courses", icon: BookOpen, roles: ["admin"] },
      { label: "Faculty", to: "/app/academic/faculty", icon: Users, roles: ["admin"] },
      { label: "Classrooms & Labs", to: "/app/academic/classrooms", icon: Building2, roles: ["admin"] },
      { label: "Student Cohorts", to: "/app/academic/cohorts", icon: GraduationCap, roles: ["admin"] },
    ],
  },
  {
    title: "AI & OPTIMIZATION",
    items: [
      { label: "AI Assistant", to: "/app/assistant", icon: Bot, roles: ["admin", "faculty", "student"] },
      { label: "Optimization Studio", to: "/app/optimization", icon: Cpu, roles: ["admin"] },
      { label: "Smart Scheduling", to: "/app/smart-scheduling", icon: Sparkles, roles: ["admin", "faculty"] },
      { label: "AI Studio (Phase 4)", to: "/app/ai-studio", icon: Bot, roles: ["admin", "faculty"] },
    ],
  },
  {
    title: "ADMINISTRATION",
    items: [
      { label: "Timetable History", to: "/app/history", icon: History, roles: ["admin", "faculty"] },
      { label: "Campus & Exams", to: "/app/campus", icon: Building2, roles: ["admin", "faculty", "student"] },
      { label: "Notifications", to: "/app/notifications", icon: Bell, roles: ["admin", "faculty", "student"] },
      { label: "Settings", to: "/app/settings", icon: Settings, roles: ["admin", "faculty", "student"] },
    ],
  },
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const role: UserRole = user?.role || "student";

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const breadcrumb = location.pathname
    .replace("/app/", "")
    .split("/")
    .filter(Boolean)
    .map((s) => s.replace(/-/g, " "))
    .join(" / ");

  const renderNav = (onLinkClick?: () => void) => (
    <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
      {NAV_GROUPS.map((group) => {
        const visible = group.items.filter((i) => i.roles.includes(role));
        if (!visible.length) return null;
        return (
          <div key={group.title}>
            {!collapsed && (
              <p className="px-3 mb-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                {group.title}
              </p>
            )}
            <div className="space-y-1">
              {visible.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={onLinkClick}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-blue-50 text-blue-700 dark:bg-blue-950/70 dark:text-blue-300"
                        : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                    )
                  }
                >
                  <item.icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] dark:bg-[#0F172A] text-slate-900 dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "no-print hidden lg:flex flex-col border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 transition-all duration-200",
          collapsed ? "w-20" : "w-64"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 dark:border-slate-800 px-4">
          <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            {!collapsed && <span className="font-bold tracking-tight truncate">UniOptima AI</span>}
          </Link>
          <button
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        {renderNav()}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="no-print fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-72 flex-col bg-white dark:bg-slate-950 border-r border-slate-200 dark:border-slate-800">
            <div className="flex h-16 items-center justify-between border-b border-slate-200 dark:border-slate-800 px-4">
              <span className="font-bold">UniOptima AI</span>
              <button onClick={() => setMobileOpen(false)} aria-label="Close navigation">
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNav(() => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="no-print sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-950/90 px-4 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="text-sm font-medium capitalize text-slate-600 dark:text-slate-300">
              {breadcrumb || "Dashboard"}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Badge variant="primary" className="hidden sm:inline-flex">
              2026-EVEN
            </Badge>
            <button
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="hidden sm:flex items-center gap-2 border-l border-slate-200 dark:border-slate-800 pl-3">
              <div className="text-right">
                <p className="text-xs font-semibold leading-tight">{user?.full_name}</p>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">{role}</p>
              </div>
            </div>
            <button
              onClick={handleLogout}
              aria-label="Sign out"
              className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/50"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
