import { Link, useOutletContext } from "react-router-dom";
import { api } from "../api";
import { AlertBadge, Badge, ErrorBox, Loading, Meter, ReportCard } from "../components/ui";
import { fmtAgo, fmtDate, todayISO } from "../format";
import { useLoad } from "../hooks";

export default function Overview() {
  const { refreshNav } = useOutletContext();
  const dash = useLoad(() => api("/dashboard/"), []);
  const feed = useLoad(() => api("/reports/", { params: { date: todayISO() } }), []);

  if (dash.loading && !dash.data) return <Loading />;
  if (dash.error) return <ErrorBox error={dash.error} onRetry={dash.reload} />;
  const d = dash.data;
  if (!d.sites.length) return <GettingStarted company={d.company} />;
  const reported = d.sites.filter((s) => s.reported_today).length;
  const workers = d.sites.reduce((n, s) => n + (s.workers_today || 0), 0);
  const openIssues = d.sites.reduce((n, s) => n + s.open_issues, 0);

  async function ack(id) {
    await api(`/alerts/${id}/`, { method: "PATCH", body: { acknowledged: true } });
    dash.setData((x) => ({ ...x, unacknowledged_alerts: x.unacknowledged_alerts.filter((a) => a.id !== id) }));
    refreshNav();
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Good {greeting()}</h1>
          <p>{fmtDate(d.date, { weekday: "long", day: "numeric", month: "long" })} · {d.company}</p>
        </div>
        <Link className="btn" to="/app/ask">Ask about your sites →</Link>
      </div>

      <div className="stats">
        <Stat label="Sites reported today" value={`${reported} / ${d.sites.length}`}
          sub={reported < d.sites.length ? `${d.sites.length - reported} still to report` : "All sites in"} />
        <Stat label="Workers on site today" value={workers || "—"} sub="from today's reports" />
        <Stat label="Open issues" value={openIssues} sub={<Link to="/app/issues">View issues</Link>} />
        <Stat label="Reports to check" value={d.reports_needing_review}
          sub={d.reports_needing_review ? <Link to="/app/review">Open review queue</Link> : "Nothing to check"} />
      </div>

      <div className="grid grid-3" style={{ marginBottom: 16 }}>
        {d.sites.map((s) => <SiteCard key={s.id} site={s} />)}
      </div>

      <div className="grid grid-2">
        <div className="stack">
          <div className="card">
            <div className="card-head"><h2>Today's reports</h2><span className="muted small">{feed.data?.count ?? 0} received</span></div>
            {feed.loading && !feed.data ? <Loading /> : feed.data?.results.length ? (
              <div className="list">
                {feed.data.results.map((r) => <div className="list-item" key={r.id}><div className="grow"><ReportCard report={r} showSite /></div></div>)}
              </div>
            ) : <div className="empty">No reports yet today.</div>}
          </div>
        </div>

        <div className="card">
          <div className="card-head"><h2>Needs your attention</h2><Link className="small" to="/app/alerts">All alerts</Link></div>
          {d.unacknowledged_alerts.length ? (
            <div className="list">
              {d.unacknowledged_alerts.map((a) => (
                <div className="list-item" key={a.id}>
                  <div className="grow">
                    <div className="row spread"><AlertBadge kind={a.kind} /><span className="muted small">{fmtAgo(a.created_at)}</span></div>
                    <div style={{ marginTop: 6 }}>{a.message}</div>
                    <button className="btn btn-sm" style={{ marginTop: 8 }} onClick={() => ack(a.id)}>Mark as seen</button>
                  </div>
                </div>
              ))}
            </div>
          ) : <div className="empty">✓ Nothing needs attention.</div>}
        </div>
      </div>
    </>
  );
}

function GettingStarted({ company }) {
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Welcome to SiteLog</h1>
          <p>{company}</p>
        </div>
      </div>
      <div className="card getting-started">
        <h2>Let's get your first site reporting</h2>
        <ol>
          <li><b>Add your sites:</b> the projects you want daily reports from.</li>
          <li><b>Add who reports:</b> the foremen or supervisors, with their WhatsApp numbers.</li>
          <li><b>They send a voice note, text or photo</b> after work. It shows up here as progress, materials,
            attendance and issues.</li>
        </ol>
        <Link className="btn btn-primary" to="/app/setup">Add your first site →</Link>
      </div>
    </>
  );
}

function Stat({ label, value, sub }) {
  return (
    <div className="card stat">
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      <div className="sub">{sub}</div>
    </div>
  );
}

function SiteCard({ site: s }) {
  return (
    <Link to={`/app/sites/${s.id}`} className="card site-card">
      <div className="row spread">
        <h2>{s.name}</h2>
        {s.reported_today ? <Badge tone="good">Reported</Badge> : <Badge tone="serious" icon="⏱">No report yet</Badge>}
      </div>
      <div>
        <div className="muted small" style={{ marginBottom: 4 }}>Overall progress</div>
        <Meter value={s.progress_percent} labelText={`${s.name} progress`} />
      </div>
      <div className="facts">
        <div className="fact"><b>{s.workers_today ?? "—"}</b><span>workers today</span></div>
        <div className="fact"><b>{s.tasks_today}</b><span>tasks logged</span></div>
        <div className="fact"><b>{s.open_issues}</b><span>open issues</span></div>
      </div>
      {s.behind_stages.length > 0 && <div><Badge tone="serious" icon="⏰">Behind: {s.behind_stages.join(", ")}</Badge></div>}
    </Link>
  );
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "morning" : h < 17 ? "afternoon" : "evening";
}
