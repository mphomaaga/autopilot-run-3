import type { Estimate } from "../../api/types";
import { formatMg } from "../../lib/format";
import { formatTime } from "../../lib/time";
import styles from "./Home.module.css";

const W = 360;
const H = 230;
const LEFT = 40;
const RIGHT = 14;
const TOP = 34;
const BOTTOM = 30;
const HOUR = 3_600_000;

/** A y-axis maximum that fits `max`, in steps of 50 mg and never below 100 mg. */
function axisMax(max: number): number {
  return Math.max(100, Math.ceil(max / 50) * 50);
}

/** The caffeine curve for today, drawn as plain SVG from `curve.start` to `curve.end`. */
export default function CurveChart({ estimate }: { estimate: Estimate }) {
  const { curve, bedtime } = estimate;
  const start = new Date(curve.start).getTime();
  const end = new Date(curve.end).getTime();
  const span = Math.max(end - start, 1);
  const now = new Date(estimate.as_of).getTime();
  const bed = new Date(bedtime.at).getTime();

  const peak = Math.max(estimate.current_mg, bedtime.estimated_mg, ...curve.points.map((p) => p.mg));
  const top = axisMax(peak);

  const plotW = W - LEFT - RIGHT;
  const plotH = H - TOP - BOTTOM;
  const clamp = (t: number) => Math.min(Math.max(t, start), end);
  const x = (t: number) => LEFT + ((clamp(t) - start) / span) * plotW;
  const y = (mg: number) => TOP + plotH - (Math.max(mg, 0) / top) * plotH;

  // Two points share a time at each drink, so the line goes straight up there.
  const coords = curve.points.map((p) => `${x(new Date(p.at).getTime()).toFixed(1)},${y(p.mg).toFixed(1)}`);
  const line = coords.length > 0 ? `M${coords.join(" L")}` : "";
  const area = coords.length > 0 ? `${line} L${x(end).toFixed(1)},${y(0)} L${x(start).toFixed(1)},${y(0)} Z` : "";

  // A label every 6 hours from midnight. Past 24:00 the time belongs to tomorrow.
  const xTicks: { t: number; label: string; tomorrow: boolean }[] = [];
  for (let h = 0; start + h * HOUR <= end; h += 6) {
    const t = start + h * HOUR;
    xTicks.push({ t, label: h === 24 ? "24:00" : formatTime(new Date(t)), tomorrow: h > 24 });
  }
  const yTicks = [0, top / 2, top];

  const nowX = x(now);
  const bedX = x(bed);
  const closeTogether = Math.abs(nowX - bedX) < 56;
  const anchor = (px: number) => (px > LEFT + plotW * 0.6 ? "end" : "start");
  const labelDx = (px: number) => (px > LEFT + plotW * 0.6 ? -4 : 4);

  const summary =
    `Caffeine in your system today. Now ${formatMg(estimate.current_mg)}. ` +
    `At bedtime ${formatTime(bedtime.at)}, about ${formatMg(bedtime.estimated_mg)}.`;

  return (
    <svg
      className={styles.chart}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={summary}
      preserveAspectRatio="xMidYMid meet"
    >
      {yTicks.map((mg) => (
        <g key={mg}>
          <line x1={LEFT} x2={W - RIGHT} y1={y(mg)} y2={y(mg)} className={styles.grid} />
          <text x={LEFT - 6} y={y(mg) + 4} textAnchor="end" className={styles.axis}>
            {Math.round(mg)}
          </text>
        </g>
      ))}
      <text x={4} y={TOP - 18} className={styles.axis}>
        mg
      </text>
      {xTicks.map((tick) => (
        <text key={tick.t} x={x(tick.t)} y={H - 8} textAnchor="middle" className={styles.axis}>
          {tick.label}
          {tick.tomorrow ? " +1" : ""}
        </text>
      ))}
      {area && <path d={area} className={styles.area} />}
      {line && <path d={line} className={styles.curve} />}

      <line x1={bedX} x2={bedX} y1={TOP - 6} y2={TOP + plotH} className={styles.bedLine} />
      <circle cx={bedX} cy={y(bedtime.estimated_mg)} r={4} className={styles.bedDot} />
      <text
        x={bedX + labelDx(bedX)}
        y={closeTogether ? TOP - 20 : TOP - 10}
        textAnchor={anchor(bedX)}
        className={styles.bedLabel}
      >
        Bedtime
      </text>

      <line x1={nowX} x2={nowX} y1={TOP - 6} y2={TOP + plotH} className={styles.nowLine} />
      <circle cx={nowX} cy={y(estimate.current_mg)} r={4} className={styles.nowDot} />
      <text
        x={nowX + labelDx(nowX)}
        y={TOP - 10}
        textAnchor={closeTogether && bedX > nowX ? "end" : anchor(nowX)}
        className={styles.nowLabel}
      >
        Now
      </text>
    </svg>
  );
}
