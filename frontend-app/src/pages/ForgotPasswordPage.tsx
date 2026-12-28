import React, { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Sparkles } from "lucide-react";
import { Alert, Button, Card, Input } from "@/components/ui";
import { authApi, ApiError } from "@/services/apiClient";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await authApi.requestPasswordReset(email);
      setMessage(res.message);
      if (res.reset_token) setResetToken(res.reset_token);
      setStep("confirm");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to request password reset.");
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await authApi.confirmPasswordReset(resetToken, newPassword);
      setMessage(res.message);
      setStep("done");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reset password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] dark:bg-[#0F172A] px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <Link to="/" className="inline-flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="text-xl font-bold">UniOptima AI</span>
          </Link>
        </div>
        <Card className="p-6 sm:p-8">
          <h1 className="text-lg font-bold mb-1">Reset your password</h1>
          <p className="text-sm text-slate-500 mb-5">
            {step === "request"
              ? "Enter your university email to receive a single-use reset token."
              : step === "confirm"
              ? "Enter your reset token and choose a new password."
              : "Your password has been updated."}
          </p>

          {error && <Alert variant="error" className="mb-4">{error}</Alert>}
          {message && <Alert variant="success" className="mb-4">{message}</Alert>}

          {step === "request" && (
            <form onSubmit={handleRequest} className="space-y-4">
              <div>
                <label htmlFor="reset-email" className="block text-sm font-medium mb-1">Email</label>
                <Input
                  id="reset-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="user@galgotias.edu.in"
                />
              </div>
              <Button type="submit" className="w-full" disabled={loading}>
                {loading ? "Sending..." : "Request Reset Token"}
              </Button>
            </form>
          )}

          {step === "confirm" && (
            <form onSubmit={handleConfirm} className="space-y-4">
              <div>
                <label htmlFor="reset-token" className="block text-sm font-medium mb-1">Reset Token</label>
                <Input
                  id="reset-token"
                  required
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="new-pass" className="block text-sm font-medium mb-1">New Password</label>
                <Input
                  id="new-pass"
                  type="password"
                  minLength={8}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <Button type="submit" className="w-full" disabled={loading}>
                {loading ? "Updating..." : "Update Password"}
              </Button>
            </form>
          )}

          <div className="mt-5 text-center">
            <Link to="/login" className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 hover:text-blue-700">
              <ArrowLeft className="h-4 w-4" /> Back to Sign In
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
