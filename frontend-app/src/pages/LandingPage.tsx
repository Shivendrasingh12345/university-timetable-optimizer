import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Bot,
  Building2,
  CalendarDays,
  CheckCircle2,
  Cpu,
  GraduationCap,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Users,
} from "lucide-react";
import { Button, Card, Badge } from "@/components/ui";
import { useTheme } from "@/context/ThemeContext";

const FEATURES = [
  {
    icon: Cpu,
    title: "Greedy & Genetic Optimization",
    desc: "Generate deterministic baseline schedules in milliseconds or evolve multi-objective timetables with constraint repair.",
  },
  {
    icon: ShieldCheck,
    title: "Real-Time Conflict Detection",
    desc: "Enforce zero faculty, classroom, cohort, capacity, lunch-break, and overlapping-interval violations.",
  },
  {
    icon: Users,
    title: "Faculty Workload Optimization",
    desc: "Balance weekly teaching hours using actual session duration and respect faculty availability windows.",
  },
  {
    icon: Building2,
    title: "Classroom & Lab Utilization",
    desc: "Match room capacities and laboratory equipment requirements while maximizing campus space efficiency.",
  },
  {
    icon: Bot,
    title: "RBAC-Secured AI Assistant",
    desc: "Query schedules, check room availability, and propose validated rescheduling changes with audit logging.",
  },
  {
    icon: BarChart3,
    title: "Live Analytics & Versioning",
    desc: "Track room utilization, workload balance, fitness convergence, and Draft-to-Published timetable versions.",
  },
];

const STEPS = [
  { step: "01", title: "Import Academic Data", desc: "Upload validated CSV or Excel files for courses, faculty, rooms, cohorts, and time slots." },
  { step: "02", title: "Run Intelligent Optimization", desc: "Choose Greedy Baseline or Multi-Objective Genetic Algorithm with configurable parameters." },
  { step: "03", title: "Review, Approve & Publish", desc: "Inspect analytics, resolve conflicts, approve versions, and publish to Faculty and Student portals." },
];

const FAQS = [
  {
    q: "How does UniOptima AI prevent scheduling conflicts?",
    a: "Every generated and edited schedule is validated against hard constraints including faculty double-booking, room double-booking, cohort overlap, room capacity, and overlapping time intervals.",
  },
  {
    q: "Who can edit or publish university timetables?",
    a: "Server-side Role-Based Access Control (RBAC) ensures only authenticated Administrators can approve or publish timetables. Faculty manage their own availability, and Students view published schedules.",
  },
  {
    q: "Can we import existing university spreadsheets?",
    a: "Yes. UniOptima AI supports both CSV and Excel (.xlsx) imports with a pre-save validation preview that highlights missing fields, duplicates, and overlapping time slots.",
  },
];

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-[#F8FAFC] dark:bg-[#0F172A] text-slate-900 dark:text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-slate-800 bg-white/85 dark:bg-slate-950/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-bold tracking-tight">UniOptima AI</span>
              <span className="hidden sm:block text-[11px] text-slate-500 dark:text-slate-400 -mt-1">
                Intelligent Scheduling. Smarter Campuses.
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-600 dark:text-slate-300">
            <a href="#features" className="hover:text-blue-600 dark:hover:text-blue-400">Features</a>
            <a href="#how-it-works" className="hover:text-blue-600 dark:hover:text-blue-400">How It Works</a>
            <a href="#solutions" className="hover:text-blue-600 dark:hover:text-blue-400">Solutions</a>
            <a href="#faq" className="hover:text-blue-600 dark:hover:text-blue-400">About</a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link to="/login">
              <Button variant="ghost" size="sm">Sign In</Button>
            </Link>
            <Link to="/login">
              <Button size="sm">Get Started</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 pt-16 pb-20 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="mx-auto max-w-3xl text-center"
        >
          <Badge variant="primary" className="mb-4 px-3 py-1">
            Intelligent Scheduling. Smarter Campuses.
          </Badge>
          <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-6xl">
            Smarter Timetables. Seamless Campus Operations.
          </h1>
          <p className="mt-6 text-lg text-slate-600 dark:text-slate-300 leading-relaxed">
            Generate conflict-free university timetables, optimize academic resources and manage
            campus scheduling through intelligent automation.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link to="/login">
              <Button size="lg">
                Get Started <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/login?demo=1">
              <Button variant="outline" size="lg">
                Explore Demo
              </Button>
            </Link>
          </div>
        </motion.div>

        {/* Product Dashboard Preview */}
        <Card className="mt-14 overflow-hidden border-slate-200 dark:border-slate-800 p-4 sm:p-6">
          <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3 mb-4">
            <div className="flex items-center gap-2">
              <span className="h-3 w-3 rounded-full bg-red-400" />
              <span className="h-3 w-3 rounded-full bg-amber-400" />
              <span className="h-3 w-3 rounded-full bg-green-400" />
              <span className="ml-2 text-xs font-medium text-slate-500">UniOptima AI — Academic Scheduling Workspace</span>
            </div>
            <Badge variant="teal">Live FastAPI + PostgreSQL</Badge>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-4">
              <p className="text-xs font-medium text-slate-500">Optimization Engines</p>
              <p className="mt-1 text-lg font-bold">Greedy + Genetic Algorithm</p>
              <p className="mt-1 text-xs text-slate-500">Multi-objective fitness with constraint repair</p>
            </div>
            <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-4">
              <p className="text-xs font-medium text-slate-500">Role-Based Portals</p>
              <p className="mt-1 text-lg font-bold">Admin • Faculty • Student</p>
              <p className="mt-1 text-xs text-slate-500">JWT + Argon2id authentication & audit logs</p>
            </div>
            <div className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-4">
              <p className="text-xs font-medium text-slate-500">Timetable Lifecycle</p>
              <p className="mt-1 text-lg font-bold">Draft → Approved → Published</p>
              <p className="mt-1 text-xs text-slate-500">Version history, diff comparison & restore</p>
            </div>
          </div>
        </Card>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-3xl font-bold tracking-tight">Built for Real University Scheduling</h2>
            <p className="mt-3 text-slate-600 dark:text-slate-400">
              Every module connects directly to persistent relational storage and validated scheduling constraints.
            </p>
          </div>
          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <Card key={f.title} className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 dark:bg-blue-950 text-blue-600 dark:text-blue-400">
                  <f.icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{f.desc}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-3xl font-bold tracking-tight text-center">How UniOptima AI Works</h2>
          <div className="mt-12 grid gap-6 md:grid-cols-3">
            {STEPS.map((s) => (
              <Card key={s.step} className="p-6">
                <span className="text-xs font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400">
                  Step {s.step}
                </span>
                <h3 className="mt-2 text-lg font-semibold">{s.title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{s.desc}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Solutions by Role */}
      <section id="solutions" className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-3xl font-bold tracking-tight text-center">Tailored Portals for Every Stakeholder</h2>
          <div className="mt-12 grid gap-6 md:grid-cols-3">
            {[
              {
                icon: ShieldCheck,
                role: "Universities & Administrators",
                points: ["Run Greedy & Genetic optimization jobs", "Manage courses, faculty, rooms & cohorts", "Approve, publish & compare timetable versions"],
              },
              {
                icon: CalendarDays,
                role: "Faculty Members",
                points: ["View personal weekly teaching schedule", "Track weekly teaching hours & workload", "Manage personal availability windows"],
              },
              {
                icon: GraduationCap,
                role: "Students",
                points: ["View published section timetables", "Inspect course, faculty & classroom details", "Export schedules to PDF or CSV"],
              },
            ].map((item) => (
              <Card key={item.role} className="p-6">
                <item.icon className="h-6 w-6 text-indigo-600 dark:text-indigo-400" />
                <h3 className="mt-3 text-lg font-semibold">{item.role}</h3>
                <ul className="mt-4 space-y-2.5 text-sm text-slate-600 dark:text-slate-400">
                  {item.points.map((p) => (
                    <li key={p} className="flex items-start gap-2">
                      <CheckCircle2 className="h-4 w-4 text-teal-500 shrink-0 mt-0.5" />
                      <span>{p}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-3xl font-bold tracking-tight text-center">Frequently Asked Questions</h2>
          <div className="mt-10 space-y-4">
            {FAQS.map((item) => (
              <Card key={item.q} className="p-5">
                <h3 className="font-semibold text-slate-900 dark:text-white">{item.q}</h3>
                <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">{item.a}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-10 text-center text-sm text-slate-500 dark:text-slate-400">
        <div className="mx-auto max-w-7xl px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            UniOptima AI — Intelligent Scheduling. Smarter Campuses.
          </span>
          <div className="flex items-center gap-6">
            <a href="/docs" className="hover:text-blue-600">API Docs</a>
            <Link to="/login" className="hover:text-blue-600">Sign In</Link>
            <a href="/static/index.html" className="hover:text-blue-600">Legacy UI</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
