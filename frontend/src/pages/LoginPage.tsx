import { BarChart3, LogIn } from "lucide-react";
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { apiError } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Button, TextInput } from "@/components/ui";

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
    <div className="flex min-h-screen">
      <div className="hidden w-1/2 flex-col justify-between bg-navy-900 p-10 text-white lg:flex">
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-md bg-white/10"><BarChart3 className="h-5 w-5" /></div>
          <span className="font-semibold">CO–PO Attainment Portal</span>
        </div>
        <div className="max-w-md">
          <h1 className="text-3xl font-semibold leading-tight">One source of truth for course and program outcome attainment.</h1>
          <p className="mt-4 text-navy-100">Collect CIE, SEE and CES data, validate it, calculate attainment with configurable institutional rules and generate the standard six-sheet workbook.</p>
          <ul className="mt-6 space-y-2 text-sm text-navy-200">
            <li>• Question-wise marks entry mapped to course outcomes</li>
            <li>• Validated imports with preview, corrections and history</li>
            <li>• Reproducible, auditable calculations</li>
          </ul>
        </div>
        <p className="text-xs text-navy-300">MCA minor project · Standardizing CO–PO Attainment</p>
      </div>
      <div className="flex flex-1 items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4" noValidate>
          <div>
            <h2 className="text-xl font-semibold text-slate-900">Sign in</h2>
            <p className="mt-1 text-sm text-slate-500">Use the account issued by your administrator.</p>
          </div>
          {error && <Alert tone="error">{error}</Alert>}
          <TextInput label="Email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} error={emailErr} />
          <TextInput label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={pwErr} />
          <Button type="submit" className="w-full" loading={busy} icon={<LogIn className="h-4 w-4" />}>Sign in</Button>
          {import.meta.env.VITE_SHOW_DEMO_LOGINS !== "false" && <p className="rounded-md bg-slate-100 p-3 text-xs text-slate-600">
            Demo accounts (synthetic data): <code>admin@demo.local</code>, <code>faculty1@demo.local</code>, <code>coordinator@demo.local</code> · password <code>Demo@12345</code>
          </p>}
        </form>
      </div>
    </div>
  );
}
