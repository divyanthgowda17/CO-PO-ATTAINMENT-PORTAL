import { BarChart3, LogIn } from "lucide-react";
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { apiError } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Button, TextInput } from "@/components/ui";
import { DEPARTMENT, INSTITUTION, PRODUCT } from "@/lib/brand";

export function LoginPage() {
  const { login, user } = useAuth();
  const nav = useNavigate();
  const loc = useLocation() as { state?: { from?: string } };
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [touched, setTouched] = useState(false);

  if (user) return <Navigate to={loc.state?.from ?? "/"} replace />;
  const emailErr = touched && !/^\S+@\S+$/.test(email) ? "Enter a valid email address" : null;
  const pwErr = touched && !password ? "Password is required" : null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (!/^\S+@\S+$/.test(email) || !password) return;
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      nav(loc.state?.from ?? "/", { replace: true });
    } catch (err) {
      setError(apiError(err).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-white lg:flex-row">
      <div className="flex flex-col justify-between gap-8 bg-navy-900 p-6 text-white lg:w-[46%] lg:p-12">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-navy-900"><BarChart3 className="h-5 w-5" aria-hidden /></div>
          <div>
            <p className="font-semibold leading-tight">{INSTITUTION}</p>
            <p className="text-sm leading-tight text-navy-200">{DEPARTMENT}</p>
          </div>
        </div>
        <div className="hidden max-w-md lg:block">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight">{PRODUCT}</h1>
          <p className="mt-4 text-base leading-relaxed text-navy-100">Record CIE, SEE and course exit survey data, calculate course outcome attainment, and download the six-sheet workbook for each course.</p>
        </div>
        <p className="hidden text-xs text-navy-300 lg:block">Sign-ins, mark changes and calculations are recorded in the audit log.</p>
      </div>
      <div className="flex flex-1 items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-5" noValidate>
          <div>
            <h2 className="text-2xl font-semibold tracking-tight text-slate-900">Sign in</h2>
            <p className="mt-1 text-sm text-slate-600">Use the account given to you by the portal administrator.</p>
          </div>
          {error && <Alert tone="error">{error}</Alert>}
          <TextInput label="Email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} error={emailErr} />
          <TextInput label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={pwErr} />
          <Button type="submit" className="w-full py-2.5" loading={busy} icon={<LogIn className="h-4 w-4" />}>Sign in</Button>
        </form>
      </div>
    </div>
  );
}
