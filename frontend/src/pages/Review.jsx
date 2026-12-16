import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { api, apiAll } from "../api";
import { ErrorBox, Loading, ReportCard } from "../components/ui";
import { fmtDate } from "../format";
import { useLoad } from "../hooks";

/** Reports the AI wasn't sure about (or couldn't read). A supervisor fixes and approves them. */
export default function Review() {
  const { refreshNav } = useOutletContext();
  const data = useLoad(async () => {
    const [review, failed, sites] = await Promise.all([
      apiAll("/reports/", { status: "needs_review" }),
      apiAll("/reports/", { status: "failed" }),
      apiAll("/sites/"),
    ]);
    return { reports: [...review, ...failed], sites };
  }, []);

  const done = (id) => {
    data.setData((d) => ({ ...d, reports: d.reports.filter((r) => r.id !== id) }));
    refreshNav();
  };
  const replace = (r) => data.setData((d) => ({ ...d, reports: d.reports.map((x) => (x.id === r.id ? r : x)) }));

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Review queue</h1>
          <p>Reports the AI wasn't sure about. Check the details, fix the site or date if needed, then approve.</p>
        </div>
      </div>
      {data.loading && !data.data ? <Loading /> : data.error ? <ErrorBox error={data.error} onRetry={data.reload} /> :
        data.data.reports.length === 0 ? <div className="card empty">✓ All reports are checked.</div> : (
          <div className="stack">
            {data.data.reports.map((r) => (
              <div className="card" key={r.id}>
                <div className="muted small" style={{ marginBottom: 8 }}>{fmtDate(r.report_date)}</div>
                <ReportCard report={r}>
                  <ReviewControls report={r} sites={data.data.sites} onDone={done} onChange={replace} />
                </ReportCard>
              </div>
            ))}
          </div>
        )}
    </>
  );
}

function ReviewControls({ report, sites, onDone, onChange }) {
  const [site, setSite] = useState(report.site || "");
  const [date, setDate] = useState(report.report_date);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState(null);
  const dirty = String(site) !== String(report.site || "") || date !== report.report_date;

  async function run(kind, fn) {
    setBusy(kind);
    setError(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(""); }
  }
  const save = () => api(`/reports/${report.id}/`, { method: "PATCH", body: { site: site || null, report_date: date } });

  return (
    <div style={{ marginTop: 14 }}>
      <div className="row">
        <label className="row small" style={{ gap: 6 }}>Site
          <select className="select" value={site} onChange={(e) => setSite(e.target.value)}>
            <option value="">— choose —</option>
            {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
        <label className="row small" style={{ gap: 6 }}>Date
          <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        <button className="btn btn-primary btn-sm" disabled={!!busy || !site}
          onClick={() => run("approve", async () => {
            if (dirty) await save();
            await api(`/reports/${report.id}/approve/`, { method: "POST" });
            onDone(report.id);
          })}>
          {busy === "approve" ? "Saving…" : "✓ Looks right, approve"}
        </button>
        <button className="btn btn-sm" disabled={!!busy}
          onClick={() => run("rerun", async () => {
            if (dirty) await save();
            const r = await api(`/reports/${report.id}/reprocess/`, { method: "POST" });
            r.status === "processed" ? onDone(r.id) : onChange(r);
          })}>
          {busy === "rerun" ? "Running AI…" : "↻ Re-run AI"}
        </button>
      </div>
      {error && <div style={{ marginTop: 8 }}><ErrorBox error={error} /></div>}
    </div>
  );
}
