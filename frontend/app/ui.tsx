import type { ReactNode } from "react";
import { Activity, CircleHelp, Wind } from "lucide-react";
import { ApiError, errorMessage, formatNumber, formatTime } from "./api-client";

export function Brand() {
  return <span className="brand"><span className="brand-icon"><Wind size={20} /></span><span>AERIS<small>AIR INTELLIGENCE</small></span></span>;
}

export function Panel({ title, subtitle, action, children, className = "" }: {
  title: string; subtitle?: string; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return <section className={`panel ${className}`}><div className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>;
}

export function State({ children, error, loading, model, empty = "Belum ada data untuk ditampilkan." }: {
  children?: ReactNode; error?: unknown; loading?: boolean; model?: boolean; empty?: string;
}) {
  if (loading) return <div className="state" role="status"><Activity size={17} /> Memuat data…</div>;
  if (error) return <div className="state error" role="status"><CircleHelp size={17} /><div>{errorMessage(error, model)}
    {error instanceof ApiError && error.requestId && <small>ID permintaan {error.requestId}</small>}</div></div>;
  return children || <div className="state"><CircleHelp size={17} /> {empty}</div>;
}

export function Chart({ points, forecast = false }: {
  points: { time: string; value: number | null }[]; forecast?: boolean;
}) {
  const valid = points.filter(point => point.value !== null);
  if (!valid.length) return <State empty="Belum ada nilai PM2.5 dalam rentang ini." />;
  const width = 720;
  const height = 218;
  const left = 48;
  const right = 14;
  const top = 15;
  const bottom = 32;
  const start = Date.parse(points[0].time);
  const end = Date.parse(points[points.length - 1].time);
  const maxValue = valid.reduce((max, point) => Math.max(max, point.value ?? 0), 0);
  const max = Math.max(10, Math.ceil(maxValue / 10) * 10);
  function x(time: string) { return end === start ? width / 2 : left + (Date.parse(time) - start) / (end - start) * (width - left - right); }
  function y(value: number) { return top + (1 - value / max) * (height - top - bottom); }
  const line = points.map((point, index) => {
    if (point.value === null) return "";
    const command = index === 0 || points[index - 1].value === null ? "M" : "L";
    return `${command}${x(point.time)},${y(point.value)}`;
  }).join(" ");
  const labels = start === end ? [start] : [start, Math.round((start + end) / 2), end];
  return <figure className="chart"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={forecast ? "Grafik prakiraan PM2.5 dalam mikrogram per meter kubik" : "Grafik histori PM2.5 dalam mikrogram per meter kubik"}>
    {[0, .25, .5, .75, 1].map(fraction => <g key={fraction}><line x1={left} x2={width - right} y1={y(max * fraction)} y2={y(max * fraction)} className="chart-grid" /><text x={left - 10} y={y(max * fraction) + 4} textAnchor="end">{formatNumber(max * fraction)}</text></g>)}
    <path d={line} fill="none" stroke="currentColor" strokeWidth="2.5" strokeDasharray={forecast ? "6 4" : undefined} />
    {valid.length <= 48 && valid.map((point, index) => <circle key={index} cx={x(point.time)} cy={y(point.value!)} r="3.5" fill="currentColor"><title>{formatTime(point.time)} · {formatNumber(point.value)} µg/m³</title></circle>)}
    {labels.map((time, index) => <text key={time} x={x(new Date(time).toISOString())} y={height - 8} textAnchor={labels.length === 1 || index === 1 ? "middle" : index === 0 ? "start" : "end"}>{new Intl.DateTimeFormat("id-ID", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Jakarta" }).format(new Date(time))}</text>)}
  </svg><figcaption>PM2.5 · µg/m³ <span>Waktu Jakarta (WIB)</span></figcaption></figure>;
}
