import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { BudgetChart, DailyBars } from "../components/charts";
import { Badge, ErrorBox, Loading, Meter, ReportCard } from "../components/ui";
import { fmtDate, fmtNum, shiftDay, todayISO } from "../format";
import { useLoad } from "../hooks";

export default function SiteDetail() {
  const { id } = useParams();
  const [tab, setTab] = useState("day");
  const site = useLoad(() => api(`/sites/${id}/`), [id]);

  if (site.loading && !site.data) return <Loading />;
  if (site.error) return <ErrorBox error={site.error} onRetry={site.reload} />;
  const s = site.data;

  return (
    <>
      <div className="page-head">
        <div>
          <div className="small"><Link to="/app">← All sites</Link></div>
          <h1 style={{ marginTop: 4 }}>{s.name}</h1>
          <p>{[s.location, s.client_name && `Client: ${s.client_name}`, s.planned_end_date && `Due ${fmtDate(s.planned_end_date, { day: "numeric", month: "short", year: "numeric" })}`].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="segmented" role="tablist">
          <button role="tab" className={tab === "day" ? "on" : ""} onClick={() => setTab("day")}>Daily log</button>
          <button role="tab" className={tab === "materials" ? "on" : ""} onClick={() => setTab("materials")}>Materials</button>
        </div>
      </div>

      <div className="grid grid-2">
        {tab === "day" ? <DayLog siteId={id} /> : <Materials siteId={id} />}
        <div className="card">
          <div className="card-head"><h2>Progress</h2></div>
          <Meter value={s.progress_percent} labelText="Overall progress" />
          <hr className="divider" />
          {s.stages.map((st) => (
            <div className="stage" key={st.id}>
              <div>
                <div style={{ fontWeight: 600 }}>{st.name}</div>
                <div className="muted small">
                  {st.planned_end ? `Due ${fmtDate(st.planned_end)}` : "No date"}
                  {st.is_behind && <> · <Badge tone="serious" icon="⏰">Behind</Badge></>}
                </div>
              </div>
              <Meter value={st.percent_complete} labelText={`${st.name} progress`} />
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function DayLog({ siteId }) {
  const [day, setDay] = useState(todayISO());
  const tl = useLoad(() => api(`/sites/${siteId}/timeline/`, { params: { date: day } }), [siteId, day]);
  const isToday = day === todayISO();

  return (
    <div className="card">
      <div className="card-head">
        <h2>{fmtDate(day, { weekday: "long", day: "numeric", month: "long" })}</h2>
        <div className="row" style={{ gap: 6 }}>
          <button className="btn btn-sm" onClick={() => setDay(shiftDay(day, -1))} aria-label="Previous day">←</button>
          <input className="input btn-sm" type="date" value={day} max={todayISO()} onChange={(e) => e.target.value && setDay(e.target.value)} />
          <button className="btn btn-sm" onClick={() => setDay(shiftDay(day, 1))} disabled={isToday} aria-label="Next day">→</button>
        </div>
      </div>
      {tl.loading && !tl.data ? <Loading /> : tl.error ? <ErrorBox error={tl.error} /> : tl.data.reports.length ? (
        <div className="list">
          {tl.data.reports.map((r) => <div className="list-item" key={r.id}><div className="grow"><ReportCard report={r} /></div></div>)}
        </div>
      ) : <div className="empty">{isToday ? "No report from this site yet today." : "No reports for this day."}</div>}
    </div>
  );
}

function Materials({ siteId }) {
  const m = useLoad(() => api(`/sites/${siteId}/materials/`), [siteId]);
  const [view, setView] = useState("chart");
  const names = useMemo(() => [...new Set((m.data?.daily_use || []).map((d) => d.material_name))], [m.data]);
  const [picked, setPicked] = useState(null);
  const material = picked && names.includes(picked) ? picked : names[0];
  const unit = m.data?.budgets.find((b) => b.material === material)?.unit || "";
  const points = (m.data?.daily_use || []).filter((d) => d.material_name === material).map((d) => ({ date: d.date, value: d.quantity }));

  if (m.loading && !m.data) return <div className="card"><Loading /></div>;
  if (m.error) return <div className="card"><ErrorBox error={m.error} /></div>;

  return (
    <div className="stack">
      <div className="card">
        <div className="card-head">
          <h2>Budget vs. used</h2>
          <div className="segmented">
            <button className={view === "chart" ? "on" : ""} onClick={() => setView("chart")}>Chart</button>
            <button className={view === "table" ? "on" : ""} onClick={() => setView("table")}>Table</button>
          </div>
        </div>
        {view === "chart" ? <BudgetChart budgets={m.data.budgets} progress={m.data.progress_percent} /> : (
          <table className="table">
            <thead><tr><th>Material</th><th className="num">Planned</th><th className="num">Used</th><th className="num">% used</th><th>Unit</th></tr></thead>
            <tbody>
              {m.data.budgets.map((b) => (
                <tr key={b.material}><td>{b.material}</td><td className="num">{fmtNum(b.planned)}</td><td className="num">{fmtNum(b.used)}</td><td className="num">{b.percent_used}%</td><td>{b.unit}</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Daily use, last 14 days</h2>
          {names.length > 0 && (
            <select className="select" value={material} onChange={(e) => setPicked(e.target.value)} aria-label="Material">
              {names.map((n) => <option key={n}>{n}</option>)}
            </select>
          )}
        </div>
        {names.length ? (
          <>
            <DailyBars points={points} unit={unit} />
            <div className="muted small" style={{ marginTop: 6 }}>
              Total {fmtNum(points.reduce((a, p) => a + p.value, 0))} {unit} · busiest day {fmtNum(Math.max(...points.map((p) => p.value)))} {unit}
            </div>
          </>
        ) : <div className="empty">No material use reported in the last 14 days.</div>}
      </div>
    </div>
  );
}
