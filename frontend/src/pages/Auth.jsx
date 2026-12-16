import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { login, signup } from "../api";

function AuthShell({ title, intro, children, footer }) {
  return (
    <div className="login">
      <div className="card">
        <Link to="/" className="row auth-brand" style={{ gap: 10 }}>
          <img src="/favicon.svg" alt="" width="34" height="34" />
          <span>SiteLog</span>
        </Link>
        <h1 style={{ marginTop: 18 }}>{title}</h1>
        <p className="muted" style={{ margin: "6px 0 0" }}>{intro}</p>
        {children}
        <p className="small muted" style={{ margin: "16px 0 0", textAlign: "center" }}>{footer}</p>
      </div>
    </div>
  );
}

// Turn the API's error into a message. Field errors from sign-up come back as {field: ["message", …]}.
function describe(err, fallback) {
  if (err.status === 429) return "Too many attempts. Wait a minute and try again.";
  if (!err.status) return "Can't reach the server. Check your connection and try again.";
  if (err.status === 400 && err.data && typeof err.data === "object") {
    const msgs = Object.values(err.data).flat().filter((m) => typeof m === "string");
    if (msgs.length) return msgs.join(" ");
  }
  return fallback;
}

export function SignIn({ onAuth }) {
  const from = useLocation().state?.from || "/app";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onAuth(await login(username, password), from);
    } catch (err) {
      setError(err.status === 400 ? "Wrong email or password." : describe(err, "Sign-in failed. Try again."));
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Sign in" intro="Welcome back. See what happened on your sites today."
      footer={<>New to SiteLog? <Link to="/signup">Create an account</Link></>}>
      <form onSubmit={submit}>
        <label>Email<input className="input" value={username} onChange={(e) => setUsername(e.target.value)}
          autoComplete="username" autoFocus required /></label>
        <label>Password<input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
          autoComplete="current-password" required /></label>
        {error && <div className="error" role="alert">{error}</div>}
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </AuthShell>
  );
}

export function SignUp({ onAuth }) {
  const [f, setF] = useState({ name: "", email: "", company_name: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const field = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }) });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onAuth(await signup(f), "/app/setup");
    } catch (err) {
      setError(describe(err, "Couldn't create your account. Try again."));
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Create your account" intro="Set up your company, add your sites, and start getting reports."
      footer={<>Already have an account? <Link to="/login">Sign in</Link></>}>
      <form onSubmit={submit}>
        <label>Your name<input className="input" {...field("name")} autoComplete="name" autoFocus required /></label>
        <label>Company name<input className="input" {...field("company_name")} autoComplete="organization" required /></label>
        <label>Email<input className="input" type="email" {...field("email")} autoComplete="email" required /></label>
        <label>Password
          <input className="input" type="password" {...field("password")} autoComplete="new-password" minLength={8} required />
          <span className="small muted" style={{ fontWeight: 400 }}>At least 8 characters, not only numbers.</span>
        </label>
        {error && <div className="error" role="alert">{error}</div>}
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
      </form>
    </AuthShell>
  );
}
