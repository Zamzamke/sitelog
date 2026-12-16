import { useEffect } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api";
import { useLoad } from "../hooks";

export default function Layout({ onLogout }) {
  // Counts for the nav badges; refreshed every minute.
  const { data, reload } = useLoad(() => api("/dashboard/"), []);
  useEffect(() => {
    const id = setInterval(reload, 60_000);
    return () => clearInterval(id);
  }, [reload]);
  const review = data?.reports_needing_review || 0;
  const alerts = data?.unacknowledged_alerts?.length || 0;

  return (
    <div className="shell">
      <nav className="nav" aria-label="Main">
        <div className="brand">
          <img className="brand-mark" src="/favicon.svg" alt="" />
          SiteLog
        </div>
        <NavLink to="/app" end>Overview</NavLink>
        <NavLink to="/app/alerts">Alerts {alerts > 0 && <span className="nav-count">{alerts}</span>}</NavLink>
        <NavLink to="/app/review">Review queue {review > 0 && <span className="nav-count">{review}</span>}</NavLink>
        <NavLink to="/app/issues">Issues</NavLink>
        <NavLink to="/app/summaries">Daily summaries</NavLink>
        <NavLink to="/app/ask">Ask your sites</NavLink>
        <NavLink to="/app/setup">Sites &amp; workers</NavLink>
        <div className="nav-foot">
          <div style={{ color: "#fff", fontWeight: 600 }}>{data?.company || " "}</div>
          <button onClick={onLogout}>Sign out</button>
        </div>
      </nav>
      <main className="main">
        <Outlet context={{ refreshNav: reload }} />
      </main>
    </div>
  );
}
