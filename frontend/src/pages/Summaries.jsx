import { useState } from "react";
import { api, apiAll } from "../api";
import { ErrorBox, Loading, WaText } from "../components/ui";
import { fmtDate, fmtTime } from "../format";
import { useLoad } from "../hooks";

export default function Summaries() {
  const list = useLoad(() => apiAll("/summaries/"), []);
  const [selectedId, setSelectedId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const items = list.data || [];
  const selected = items.find((s) => s.id === selectedId) || items[0];

  async function generateToday() {
    setBusy(true);
    setError(null);
    try {
      const s = await api("/summaries/generate/", { method: "POST", body: {} });
      list.setData((l) => [s, ...(l || []).filter((x) => x.id !== s.id)]);
      setSelectedId(s.id);
    } catch (e) { setError(e); } finally { setBusy(false); }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Daily summaries</h1><p>What the owner receives on WhatsApp each evening.</p></div>
        <button className="btn btn-primary" onClick={generateToday} disabled={busy}>{busy ? "Building…" : "Preview today's summary"}</button>
      </div>
      <ErrorBox error={error} />
      {list.loading && !list.data ? <Loading /> : list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> :
        items.length === 0 ? <div className="card empty">No summaries yet. They're created at the summary time each day.</div> : (
          <div className="grid" style={{ gridTemplateColumns: "220px minmax(0, 1fr)", alignItems: "start" }}>
            <div className="card" style={{ padding: 8 }}>
              {items.map((s) => (
                <button key={s.id} onClick={() => setSelectedId(s.id)} className="btn"
                  style={{ width: "100%", justifyContent: "space-between", border: 0, marginBottom: 2,
                    background: s.id === selected?.id ? "var(--accent-soft)" : "transparent",
                    color: s.id === selected?.id ? "var(--accent)" : undefined }}>
                  {fmtDate(s.date)}
                  <span className="muted small">{s.sent_at ? "sent" : "draft"}</span>
                </button>
              ))}
            </div>
            {selected && (
              <div className="card" style={{ maxWidth: 560 }}>
                <div className="muted small" style={{ marginBottom: 10 }}>
                  {selected.sent_at ? `Sent ${fmtDate(selected.sent_at)} at ${fmtTime(selected.sent_at)}` : "Not sent yet (preview)"}
                </div>
                <WaText text={selected.text} />
              </div>
            )}
          </div>
        )}
    </>
  );
}
