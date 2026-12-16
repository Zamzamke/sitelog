import { useOutletContext } from "react-router-dom";
import { api, apiAll } from "../api";
import { AlertBadge, ErrorBox, Loading } from "../components/ui";
import { fmtDate, fmtTime } from "../format";
import { useLoad } from "../hooks";

export default function Alerts() {
  const { refreshNav } = useOutletContext();
  const alerts = useLoad(() => apiAll("/alerts/"), []);

  async function ack(a) {
    const updated = await api(`/alerts/${a.id}/`, { method: "PATCH", body: { acknowledged: !a.acknowledged } });
    alerts.setData((list) => list.map((x) => (x.id === a.id ? updated : x)));
    refreshNav();
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Alerts</h1><p>Everything SiteLog flagged. Each alert was also sent to the owner on WhatsApp.</p></div>
      </div>
      <div className="card">
        {alerts.loading && !alerts.data ? <Loading /> : alerts.error ? <ErrorBox error={alerts.error} onRetry={alerts.reload} /> :
          alerts.data.length === 0 ? <div className="empty">No alerts yet.</div> : (
            <div className="list">
              {alerts.data.map((a) => (
                <div className="list-item" key={a.id} style={{ opacity: a.acknowledged ? 0.6 : 1 }}>
                  <div style={{ width: 150, flex: "none" }}><AlertBadge kind={a.kind} /></div>
                  <div className="grow">
                    <div>{a.message}</div>
                    <div className="muted small">
                      {fmtDate(a.created_at)} {fmtTime(a.created_at)}
                      {a.sent_at ? " · sent on WhatsApp" : " · not sent"}
                    </div>
                  </div>
                  <button className="btn btn-sm" onClick={() => ack(a)}>{a.acknowledged ? "Mark unseen" : "Mark as seen"}</button>
                </div>
              ))}
            </div>
          )}
      </div>
    </>
  );
}
