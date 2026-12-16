import { Fragment } from "react";
import { fmtNum, fmtTime, label } from "../format";

export function Loading({ text = "Loading…" }) {
  return <div className="empty">{text}</div>;
}

export function ErrorBox({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="error row spread">
      <span>{error.message || String(error)}</span>
      {onRetry && <button className="btn btn-sm" onClick={onRetry}>Try again</button>}
    </div>
  );
}

// Status colour is never used alone: every badge carries an icon and text.
const TONES = {
  good: ["badge-good", "✓"],
  warning: ["badge-warning", "!"],
  serious: ["badge-serious", "▲"],
  critical: ["badge-critical", "●"],
  neutral: ["badge-neutral", ""],
};
export function Badge({ tone = "neutral", children, icon }) {
  const [cls, defIcon] = TONES[tone] || TONES.neutral;
  const i = icon ?? defIcon;
  return (
    <span className={`badge ${cls}`}>
      {i && <span aria-hidden="true">{i}</span>}
      {children}
    </span>
  );
}

export function SeverityBadge({ severity, category }) {
  if (category === "safety") return <Badge tone="critical" icon="⛑">Safety</Badge>;
  const tone = { high: "critical", medium: "serious", low: "warning" }[severity] || "neutral";
  return <Badge tone={tone}>{label(severity)}</Badge>;
}

const ALERT_META = {
  missing_report: ["serious", "⏱", "No report"],
  material_overuse: ["warning", "🧱", "Materials"],
  high_issue: ["critical", "●", "Issue"],
  safety: ["critical", "⛑", "Safety"],
  behind_schedule: ["serious", "⏰", "Behind schedule"],
};
export function AlertBadge({ kind }) {
  const [tone, icon, text] = ALERT_META[kind] || ["neutral", "", label(kind)];
  return <Badge tone={tone} icon={icon}>{text}</Badge>;
}

export function ReportStatusBadge({ status }) {
  const map = {
    processed: ["good", "Processed"],
    needs_review: ["warning", "Needs review"],
    failed: ["critical", "Failed"],
    received: ["neutral", "Processing"],
  };
  const [tone, text] = map[status] || ["neutral", label(status)];
  return <Badge tone={tone}>{text}</Badge>;
}

export function Meter({ value, labelText }) {
  const v = Math.max(0, Math.min(100, value || 0));
  return (
    <div className="meter-row" title={labelText}>
      <div className="meter" role="progressbar" aria-valuenow={v} aria-valuemin={0} aria-valuemax={100} aria-label={labelText}>
        <span style={{ width: `${v}%` }} />
      </div>
      <span className="pct">{v}%</span>
    </div>
  );
}

// Renders WhatsApp-style *bold* text.
export function WaText({ text }) {
  return (
    <div className="wa">
      {(text || "").split("\n").map((line, i) => (
        <Fragment key={i}>
          {line.split(/(\*[^*]+\*)/g).map((part, j) =>
            part.startsWith("*") && part.endsWith("*") && part.length > 2 ? <b key={j}>{part.slice(1, -1)}</b> : part
          )}
          {"\n"}
        </Fragment>
      ))}
    </div>
  );
}

const KIND_ICON = { audio: "🎤", text: "💬", image: "📷" };
const KIND_NAME = { audio: "Voice note", text: "Text", image: "Photo" };

export function ReportCard({ report, children, showSite }) {
  const r = report;
  const said = r.transcript || r.raw_text;
  return (
    <div className="report">
      <div className="report-icon" aria-label={KIND_NAME[r.kind]}>{KIND_ICON[r.kind] || "•"}</div>
      <div>
        <div className="row spread">
          <div className="row" style={{ gap: 8 }}>
            <b>{r.worker_name || "Unknown sender"}</b>
            <span className="muted small">
              {KIND_NAME[r.kind]} · {fmtTime(r.received_at)}
              {showSite && r.site_name ? ` · ${r.site_name}` : ""}
            </span>
          </div>
          {r.status !== "processed" && <ReportStatusBadge status={r.status} />}
        </div>
        {r.ai_summary && <div style={{ marginTop: 4 }}>{r.ai_summary}</div>}
        {said && r.kind !== "image" && <div className="quote">“{said}”</div>}
        {r.kind === "image" && r.media_file && (
          <a href={r.media_file} target="_blank" rel="noreferrer">
            <img className="report-photo" src={r.media_file} alt={r.image_description || "Site photo"} loading="lazy" />
          </a>
        )}
        {r.kind === "image" && r.image_description && <div className="muted small" style={{ marginTop: 6 }}>AI: {r.image_description}</div>}
        {r.error && <div className="small" style={{ color: "var(--warning-text)", marginTop: 6 }}>⚠ {r.error}</div>}
        <Extracted report={r} />
        {children}
      </div>
    </div>
  );
}

function Extracted({ report: r }) {
  const chips = [];
  r.tasks?.forEach((t) => chips.push(<span className="chip" key={`t${t.id}`}>{t.status === "done" ? "✅" : t.status === "blocked" ? "⛔" : "🔨"} {t.description}</span>));
  r.materials?.forEach((m) => chips.push(
    <span className="chip" key={`m${m.id}`}>🧱 {m.material_name}: {m.kind === "received" ? "received " : ""}{fmtNum(m.quantity)} {m.unit}</span>
  ));
  r.attendance?.forEach((a) => chips.push(
    <span className="chip" key={`a${a.id}`}>👷 {a.workers_present ?? "?"} on site{a.workers_absent ? `, ${a.workers_absent} absent` : ""}</span>
  ));
  r.issues?.forEach((i) => chips.push(
    <span className="chip" key={`i${i.id}`}><SeverityBadge severity={i.severity} category={i.category} /> {i.description}</span>
  ));
  return chips.length ? <div className="chips">{chips}</div> : null;
}
