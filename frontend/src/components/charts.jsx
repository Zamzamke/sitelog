import { useMemo, useState } from "react";
import { Badge } from "./ui";
import { fmtDate, fmtNum, shiftDay, todayISO } from "../format";

/**
 * Budget meters: one row per material. The blue fill is the amount used; the dark tick
 * marks where usage "should" be if it tracked overall project progress. Status (over budget,
 * running ahead) is shown with an icon + text badge, never colour alone.
 */
export function BudgetChart({ budgets, progress }) {
  if (!budgets?.length) return <div className="empty">No material budgets set for this site.</div>;
  return (
    <div>
      <div className="legend" style={{ marginBottom: 6 }}>
        <span><i style={{ background: "var(--series-1)" }} />Used so far</span>
        <span><i className="marker" />Expected at {progress}% progress</span>
      </div>
      {budgets.map((b) => {
        const pct = b.percent_used ?? 0;
        const status =
          pct >= 100 ? <Badge tone="critical">Over budget</Badge>
          : pct > progress + 15 ? <Badge tone="warning">Ahead of progress</Badge>
          : null;
        return (
          <div className="budget" key={b.material}>
            <div className="budget-name">{b.material}</div>
            <div className="budget-track" title={`${fmtNum(b.used)} of ${fmtNum(b.planned)} ${b.unit} (${pct}%)`}>
              <div className="budget-fill" style={{ width: `${Math.min(pct, 100)}%` }} />
              <div className="budget-marker" style={{ left: `calc(${Math.min(progress, 100)}% - 1px)` }} />
            </div>
            <div className="budget-val">
              <b>{pct}%</b> <span className="muted">· {fmtNum(b.used)} / {fmtNum(b.planned)} {b.unit}</span>
              {status && <div style={{ marginTop: 3 }}>{status}</div>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Daily bars for one series (e.g. cement used per day), with a hover tooltip per bar. */
export function DailyBars({ points, days = 14, unit = "", height = 170 }) {
  const [hover, setHover] = useState(null);
  const data = useMemo(() => {
    const byDay = Object.fromEntries(points.map((p) => [p.date, p.value]));
    const end = todayISO();
    return Array.from({ length: days }, (_, i) => {
      const date = shiftDay(end, i - days + 1);
      return { date, value: byDay[date] ?? 0 };
    });
  }, [points, days]);

  const W = 640, H = height, padL = 36, padB = 22, padT = 8;
  const max = Math.max(1, ...data.map((d) => d.value));
  const step = niceStep(max);
  const top = Math.ceil(max / step) * step;
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);
  const bw = (W - padL) / data.length;
  const barW = Math.min(28, bw - 6);
  const y = (v) => padT + (H - padT - padB) * (1 - v / top);

  return (
    <div className="bars">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Daily amounts over the last ${days} days`}>
        <g className="grid">
          {ticks.map((t) => <line key={t} x1={padL} x2={W} y1={y(t)} y2={y(t)} />)}
        </g>
        <g className="axis">
          {ticks.map((t) => <text key={t} x={padL - 6} y={y(t) + 4} textAnchor="end">{fmtNum(t)}</text>)}
          {data.map((d, i) => (i % 2 === (data.length - 1) % 2 ? (
            <text key={d.date} x={padL + bw * i + bw / 2} y={H - 6} textAnchor="middle">
              {fmtDate(d.date, { day: "numeric", month: "short" })}
            </text>
          ) : null))}
        </g>
        {data.map((d, i) => {
          const x = padL + bw * i + (bw - barW) / 2;
          const h = Math.max(0, y(0) - y(d.value));
          return (
            <g key={d.date} className={hover?.i === i ? "on" : ""}>
              {d.value > 0 && <path className="bar-path" d={roundedTop(x, y(d.value), barW, h, 4)} fill="var(--series-1)" />}
              <rect className="hit" x={padL + bw * i} y={padT} width={bw} height={H - padT - padB}
                onMouseEnter={() => setHover({ i, d, x: padL + bw * i + bw / 2, y: y(d.value) })}
                onMouseLeave={() => setHover(null)} />
            </g>
          );
        })}
        <line className="baseline" x1={padL} x2={W} y1={y(0)} y2={y(0)} />
      </svg>
      {hover && (
        <div className="tooltip" style={{ left: `${(hover.x / W) * 100}%`, top: `${(hover.y / H) * 100}%` }}>
          <b>{fmtNum(hover.d.value)} {unit}</b> · {fmtDate(hover.d.date)}
        </div>
      )}
    </div>
  );
}

// Bar with rounded data-end, square at the baseline.
function roundedTop(x, y, w, h, r) {
  r = Math.min(r, w / 2, h);
  return `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`;
}

function niceStep(max) {
  const raw = max / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const n = raw / mag;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * mag;
}
