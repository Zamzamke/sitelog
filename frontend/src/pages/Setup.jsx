import { useState } from "react";
import { Link } from "react-router-dom";
import { api, apiAll } from "../api";
import { Badge, ErrorBox, Loading } from "../components/ui";
import { label } from "../format";
import { useLoad } from "../hooks";

const ROLES = ["foreman", "supervisor", "storekeeper", "worker"];

function fieldErrors(err) {
  if (err?.status === 400 && err.data && typeof err.data === "object") {
    return Object.entries(err.data).map(([k, v]) => `${k === "non_field_errors" ? "" : label(k) + ": "}${[v].flat().join(" ")}`).join(" ");
  }
  return err?.message || "Something went wrong.";
}

export default function Setup() {
  const sites = useLoad(() => apiAll("/sites/"), []);
  const workers = useLoad(() => apiAll("/workers/"), []);

  if ((sites.loading && !sites.data) || (workers.loading && !workers.data)) return <Loading />;
  const err = sites.error || workers.error;
  if (err) return <ErrorBox error={err} onRetry={() => { sites.reload(); workers.reload(); }} />;

  const siteName = (id) => sites.data.find((s) => s.id === id)?.name;
  const step = !sites.data.length ? 1 : !workers.data.length ? 2 : 3;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Sites &amp; workers</h1>
          <p>Add your construction sites, then the people who will send reports from them on WhatsApp.</p>
        </div>
        {step === 3 && <Link className="btn btn-primary" to="/app">Go to overview →</Link>}
      </div>

      <ol className="steps" aria-label="Setup progress">
        <li className={step > 1 ? "done" : "on"}>Add a site</li>
        <li className={step > 2 ? "done" : step === 2 ? "on" : ""}>Add who reports from it</li>
        <li className={step === 3 ? "on" : ""}>They send their first WhatsApp report</li>
      </ol>

      <div className="grid setup-grid">
        <div className="card">
          <div className="card-head"><h2>Sites</h2><span className="muted small">{sites.data.length} total</span></div>
          {sites.data.length ? (
            <div className="list">
              {sites.data.map((s) => (
                <div className="list-item" key={s.id}>
                  <div className="grow">
                    <Link to={`/app/sites/${s.id}`}><b>{s.name}</b></Link>
                    <div className="muted small">{[s.location, s.client_name && `for ${s.client_name}`].filter(Boolean).join(" · ") || "No location set"}</div>
                  </div>
                  <Badge tone={s.status === "active" ? "good" : "neutral"}>{label(s.status)}</Badge>
                </div>
              ))}
            </div>
          ) : <div className="empty">No sites yet. Add your first one below.</div>}
          <hr className="divider" />
          <AddSite onAdded={(s) => sites.setData((list) => [...list, s])} />
        </div>

        <div className="card">
          <div className="card-head"><h2>Who reports</h2><span className="muted small">{workers.data.length} people</span></div>
          {workers.data.length ? (
            <div className="list">
              {workers.data.map((w) => (
                <div className="list-item" key={w.id}>
                  <div className="grow">
                    <b>{w.name}</b> <span className="muted small">· {label(w.role)}</span>
                    <div className="muted small">+{w.phone}{w.default_site && ` · usually at ${siteName(w.default_site) || "a site"}`}</div>
                  </div>
                  <RemoveWorker worker={w} onRemoved={() => workers.setData((list) => list.filter((x) => x.id !== w.id))} />
                </div>
              ))}
            </div>
          ) : <div className="empty">No one yet. Add the foreman or supervisor who will send reports.</div>}
          <hr className="divider" />
          {sites.data.length ? <AddWorker sites={sites.data} onAdded={(w) => workers.setData((list) => [...list, w])} />
            : <p className="muted small" style={{ margin: 0 }}>Add a site first, so you can say where each person works.</p>}
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <h2>How reporting works</h2>
        <p className="muted" style={{ marginBottom: 0 }}>
          Each person above sends a voice note, text or photo to your SiteLog WhatsApp number, in English, Swahili or Sheng.
          SiteLog recognises them by their phone number, works out which site they mean, and turns the message into
          progress, materials, attendance and issues on your dashboard. Each evening at 6pm a summary of the day appears
          under Daily summaries.
        </p>
      </div>
    </>
  );
}

function AddSite({ onAdded }) {
  const empty = { name: "", location: "", client_name: "", aliases: "" };
  const [f, setF] = useState(empty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const field = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }) });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onAdded(await api("/sites/", { method: "POST", body: f }));
      setF(empty);
    } catch (err) {
      setError(fieldErrors(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <h3>Add a site</h3>
      <label>Site name<input className="input" {...field("name")} placeholder="e.g. Kitengela Apartments" required /></label>
      <div className="form-row">
        <label>Location<input className="input" {...field("location")} placeholder="e.g. Kitengela, plot 14" /></label>
        <label>Client<input className="input" {...field("client_name")} placeholder="Optional" /></label>
      </div>
      <label>Other names workers use
        <input className="input" {...field("aliases")} placeholder="e.g. kitengela, plot 14" />
        <span className="small muted">Comma-separated. Helps SiteLog match reports that don't use the full name.</span>
      </label>
      {error && <div className="error" role="alert">{error}</div>}
      <div><button className="btn btn-primary" disabled={busy}>{busy ? "Adding…" : "Add site"}</button></div>
    </form>
  );
}

function AddWorker({ sites, onAdded }) {
  const empty = { name: "", phone: "", role: "foreman", default_site: sites.length === 1 ? sites[0].id : "" };
  const [f, setF] = useState(empty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const field = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }) });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onAdded(await api("/workers/", { method: "POST", body: { ...f, default_site: f.default_site || null } }));
      setF(empty);
    } catch (err) {
      setError(fieldErrors(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <h3>Add someone who reports</h3>
      <div className="form-row">
        <label>Name<input className="input" {...field("name")} placeholder="e.g. John Mwangi" required /></label>
        <label>WhatsApp number<input className="input" type="tel" {...field("phone")} placeholder="0712 345 678" required /></label>
      </div>
      <div className="form-row">
        <label>Role
          <select className="select" {...field("role")}>{ROLES.map((r) => <option key={r} value={r}>{label(r)}</option>)}</select>
        </label>
        <label>Usually at
          <select className="select" {...field("default_site")}>
            <option value="">Any site</option>
            {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      <div><button className="btn btn-primary" disabled={busy}>{busy ? "Adding…" : "Add person"}</button></div>
    </form>
  );
}

function RemoveWorker({ worker, onRemoved }) {
  const [busy, setBusy] = useState(false);
  async function remove() {
    if (!window.confirm(`Remove ${worker.name}? Their past reports stay. New messages from +${worker.phone} will get a \"not registered\" reply.`)) return;
    setBusy(true);
    try {
      await api(`/workers/${worker.id}/`, { method: "DELETE" });
      onRemoved();
    } catch (err) {
      window.alert(err.message);
      setBusy(false);
    }
  }
  return <button className="btn btn-sm" onClick={remove} disabled={busy}>Remove</button>;
}
