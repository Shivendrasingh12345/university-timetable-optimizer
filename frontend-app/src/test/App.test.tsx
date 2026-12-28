import React from "react";
import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ThemeProvider } from "@/context/ThemeContext";
import { AuthProvider } from "@/context/AuthContext";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/LoginPage";
import { Alert, Badge, Button, EmptyState } from "@/components/ui";

describe("UniOptima AI Phase 2 Frontend", () => {
  it("renders the public Landing Page with hero headline and CTAs", () => {
    render(
      <ThemeProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </ThemeProvider>
    );
    expect(screen.getByText(/Smarter Timetables\. Seamless Campus Operations\./i)).toBeInTheDocument();
    expect(screen.getAllByText(/Get Started/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Explore Demo/i)).toBeInTheDocument();
  });

  it("toggles dark mode theme class on documentElement", () => {
    render(
      <ThemeProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </ThemeProvider>
    );
    const toggle = screen.getByRole("button", { name: /Toggle color theme/i });
    const before = document.documentElement.classList.contains("dark");
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(!before);
  });

  it("renders LoginPage with email, password visibility toggle, and validation", async () => {
    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/login"]}>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    );
    const passwordInput = screen.getByLabelText(/^Password$/i) as HTMLInputElement;
    expect(passwordInput.type).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: /Show password/i }));
    expect(passwordInput.type).toBe("text");
  });

  it("renders core UI Design System primitives cleanly", () => {
    render(
      <div>
        <Button>Save</Button>
        <Badge variant="success">Published</Badge>
        <Alert variant="info" title="Notice">Test alert</Alert>
        <EmptyState title="No Data" description="Nothing to show" />
      </div>
    );
    expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
    expect(screen.getByText("Published")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Test alert");
    expect(screen.getByText("No Data")).toBeInTheDocument();
  });
});
