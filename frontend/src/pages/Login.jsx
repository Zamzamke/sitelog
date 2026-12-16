import { useState } from "react";
import { login } from "../api";

export default function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onLogin(await login(username, password));
    } catch (err) {
      setError(err.status === 400 ? "Wrong username or password." : "Can't reach the server. Is Django running?");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="card">
        <div className="row" style={{ gap: 10 }}>
          <img src="/favicon.svg" alt="" width="34" height="34" />
          <h1>SiteLog</h1>
        </div>
        <p className="muted" style={{ margin: "8px 0 0" }}>Know what happened on every site today, without driving there.</p>
        <form onSubmit={submit}>
          <label>Username<input className="input" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required /></label>
          <label>Password<input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></label>
          {error && <div className="error">{error}</div>}
          <button className="btn btn-primary" disabled={busy} style={{ justifyContent: "center", padding: "9px" }}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}
