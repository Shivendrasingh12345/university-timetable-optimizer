# User Guide — UniOptima AI

## Getting Started
1. Start the FastAPI backend:
   ```powershell
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. Start the Phase 2 React frontend:
   ```powershell
   cd frontend-app
   npm run dev
   ```
3. Open `http://localhost:5173` in your browser.

## Default Local Seed Accounts
- **Administrator**: `admin@galgotias.edu.in` / `Admin@UniOptima2026!`
- **Faculty**: `faculty@galgotias.edu.in` / `Faculty@12345`
- **Student**: `student@galgotias.edu.in` / `Student@12345`

## Key Workflows
- **Administrators**: Manage courses/faculty/classrooms/cohorts (including CSV & Excel `.xlsx` import preview), run Greedy or Genetic Algorithm optimization in Optimization Studio, save timetables to PostgreSQL, transition Draft → Under Review → Approved → Published, and inspect Analytics & Audit Logs.
- **Faculty**: View personal weekly teaching schedule, inspect Analytics, and query the AI Assistant.
- **Students**: View published section timetables, export CSV/PDF, and ask the AI Assistant about their classes.
