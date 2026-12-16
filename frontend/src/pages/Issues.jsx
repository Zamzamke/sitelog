import { useState } from "react";
import { api, apiAll } from "../api";
import { ErrorBox, Loading, SeverityBadge } from "../components/ui";
import { fmtDate, label } from "../format";
import { useLoad } from "../hooks";

const CATEGORIES = ["delay", "safety", "equipment", "material_shortage", "quality", "weather", "labour", "other"];

export default function Issues() {
  const [resolved, setResolved] = useState("false");
  const [site, setSite] = useState("");
  const [category, setCategory] = useState("");
  const sites = useLoad(() => apiAll("/sites/"), []);
  const issues = useLoad(() => apiAll("/issues/", { resolved, site, category }), [resolved, site, category]);

  async function toggle(issue) {
    await api(`/issues/${issue.id}/`, { method: "PATCH", body: { resolved: !issue.resolved } });
    issues.setData((list) => list.filter((i) => i.id !== issue.id));
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Issues</h1><p>Problems reported from site: breakdowns, shortages, safety, weather and more.</p></div>
      </div>
      <div className="row" style={{ marginBottom: 16 }}>
        <div className="segmented">
          <button className={resolved === "false" ? "on" : ""} onClick={() => setResolved("false")}>Open</button>
          <button className={resolved === "true" ? "on" : ""} onClick={() => setResolved("true")}>Resolved</button>
        </div>
        <select className="select" value={site} onChange={(e) => setSite(e.target.value)} aria-label="Site">
          <option value="">All sites</option>
          {(sites.data || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <select className="select" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
        </select>
      </div>
      <div className="card">
        {issues.loading && !issues.data ? <Loading /> : issues.error ? <ErrorBox error={issues.error} onRetry={issues.reload} /> :
          issues.data.length === 0 ? <div className="empty">{resolved === "false" ? "✓ No open issues." : "No resolved issues yet."}</div> : (
            <table className="table">
              <thead><tr><th>Date</th><th>Site</th><th>Type</th><th>Severity</th><th>What happened</th><th></th></tr></thead>
              <tbody>
                {issues.data.map((i) => (
                  <tr key={i.id}>
                    <td style={{ whiteSpace: "nowrap" }}>{fmtDate(i.date)}</td>
                    <td>{i.site_name}</td>
                    <td>{label(i.category)}</td>
                    <td><SeverityBadge severity={i.severity} category={i.category} /></td>
                    <td>{i.description}</td>
                    <td className="num"><button className="btn btn-sm" onClick={() => toggle(i)}>{i.resolved ? "Reopen" : "Mark resolved"}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </>
  );
}
