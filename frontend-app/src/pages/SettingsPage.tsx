import React, { useState } from "react";
import { Alert, Button, Card, Input } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { authApi, ApiError } from "@/services/apiClient";

export default function SettingsPage() {
  const { user } = useAuth();
  const { theme, setTheme } = useTheme();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [status, setStatus] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatus(null);
    setSaving(true);
    try {
      const res = await authApi.changePassword(currentPassword, newPassword);
      setStatus({ type: "success", text: res.message });
      setCurrentPassword("");
      setNewPassword("");
    } catch (err) {
      setStatus({ type: "error", text: err instanceof ApiError ? err.message : "Failed to update password." });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your account profile, theme preference, and password security.
        </p>
      </div>

      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold">Profile</h2>
        <div className="grid sm:grid-cols-2 gap-3 text-sm">
          <div><span className="text-xs text-slate-500 block">Full Name</span><strong>{user?.full_name}</strong></div>
          <div><span className="text-xs text-slate-500 block">Email</span><strong>{user?.email}</strong></div>
          <div><span className="text-xs text-slate-500 block">Role</span><strong className="uppercase">{user?.role}</strong></div>
        </div>
      </Card>

      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold">Appearance</h2>
        <div className="flex gap-2">
          <Button variant={theme === "light" ? "primary" : "outline"} size="sm" onClick={() => setTheme("light")}>
            Light Theme
          </Button>
          <Button variant={theme === "dark" ? "primary" : "outline"} size="sm" onClick={() => setTheme("dark")}>
            Dark Theme
          </Button>
        </div>
      </Card>

      <Card className="p-5 space-y-4">
        <h2 className="text-base font-semibold">Change Password</h2>
        {status && <Alert variant={status.type}>{status.text}</Alert>}
        <form onSubmit={handlePasswordChange} className="space-y-3 max-w-md">
          <div>
            <label className="block text-xs font-medium mb-1">Current Password</label>
            <Input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">New Password (min 8 chars)</label>
            <Input type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </div>
          <Button type="submit" disabled={saving}>{saving ? "Updating..." : "Update Password"}</Button>
        </form>
      </Card>
    </div>
  );
}
