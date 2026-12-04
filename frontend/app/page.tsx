"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Activity, ArrowRight, Bell, Bookmark, ChartNoAxesCombined, ChevronDown, ChevronRight, Clock3, Cloud, Gauge, HeartPulse, LayoutDashboard, Map, MapPin, Menu, RefreshCw, ScanLine, Search, Sparkles, UserRound, Wind } from "lucide-react";
import { AccountForm, Personal, type AuthPage } from "./account";
import { ApiError, formatNumber, formatTime, type Alert, type Anomaly, type Attribution, type Brief, type Forecast, type Freshness, type Latest, type Observation, type Session, type Station, type User } from "./api-client";
import StationMap from "./station-map";
import { Brand, Chart, Panel, State } from "./ui";
import { useApi } from "./use-api";

const navigation = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "map", label: "Peta udara", icon: Map },
  { id: "forecast", label: "Prakiraan", icon: ChartNoAxesCombined },
  { id: "alerts", label: "Smart alerts", icon: Bell },
  { id: "activity", label: "Aktivitas & kesehatan", icon: HeartPulse },
  { id: "events", label: "Kejadian polusi", icon: Activity },
  { id: "insights", label: "Faktor prakiraan", icon: ScanLine },
  { id: "brief", label: "AI Air Brief", icon: Sparkles },
  { id: "history", label: "Data historis", icon: Clock3 },
  { id: "saved", label: "Lokasi tersimpan", icon: Bookmark },
  { id: "profile", label: "Profil & preferensi", icon: UserRound },
] as const;

type NavigationView = typeof navigation[number]["id"];
type View = NavigationView | AuthPage | "welcome" | "station" | "event" | "alert-form" | "personalize";
const headings: Record<Exclude<View, AuthPage | "welcome">, [string, string]> = {
  overview: ["Udara hari ini, rencana lebih baik.", "Pantau kondisi terkini, tren historis, dan prakiraan PM2.5."],
  map: ["Peta udara", "Jelajahi stasiun pemantauan dan lihat kondisi tiap lokasi."],
  station: ["Detail stasiun", "Lihat observasi terbaru, sumber data, dan tren PM2.5."],
  forecast: ["Lihat lebih jauh. Rencanakan lebih baik.", "Prakiraan PM2.5 hingga 48 jam untuk stasiun pilihanmu."],
  alerts: ["Peringatan yang relevan buatmu.", "Lihat peringatan berdasarkan kondisi terbaru di stasiun."],
  "alert-form": ["Buat smart alert", "Atur preferensi peringatan per stasiun."],
  activity: ["Rencanakan hari dengan lebih nyaman.", "Baca rekomendasi kondisi udara dari brief stasiun."],
  events: ["Kenali lonjakan, pahami polanya.", "Pantau indikasi anomali PM2.5 di stasiun pilihanmu."],
  event: ["Analisis kejadian", "Bandingkan hasil deteksi dengan kondisi historis stasiun."],
  insights: ["Di balik sebuah prediksi.", "Lihat faktor yang berkontribusi pada prakiraan PM2.5."],
  brief: ["Satu ringkasan. Hari yang lebih siap.", "Ringkasan kualitas udara dan rekomendasi untuk stasiun pilihanmu."],
  history: ["Lihat polanya, bukan hanya angkanya.", "Telusuri observasi PM2.5 berdasarkan stasiun dan rentang waktu."],
  saved: ["Tempat penting, selalu terpantau.", "Kelola stasiun yang ingin kamu simpan."],
  profile: ["Profil dan preferensi", "Lihat informasi akun dan kelola sesi AERIS."],
  personalize: ["Udara yang relevan untuk keseharianmu.", "Simpan stasiun pertama untuk memulai."],
};

function readView(): View {
  const hash = window.location.hash.slice(1);
  if (hash === "login" || hash === "register" || hash === "reset" || hash === "welcome" || Object.hasOwn(headings, hash)) return hash as View;
  return "welcome";
}

const openMeteoSource = "open_meteo_cams_model_nowcast";

function sourceLabel(source: string) {
  return source === openMeteoSource ? "Estimasi Open-Meteo" : source;
}

const severityLabels = { low: "Rendah", medium: "Sedang", high: "Tinggi", critical: "Kritis" };
const horizons = [1, 6, 12, 24, 48] as const;
const noStations: Station[] = [];

export default function Home() {
  const [view, setView] = useState<View>("welcome");
  const [selected, setSelected] = useState<number | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [credentials, setCredentials] = useState<{ session: Session; profile: User } | null>(null);
  const [horizon, setHorizon] = useState<number>(24);
  const [days, setDays] = useState(1);
  const [intervalEnd, setIntervalEnd] = useState(() => Date.now());
  const [showTable, setShowTable] = useState(false);

  const navigate = useCallback((next: View) => { window.location.hash = next; }, []);
  const expire = useCallback(() => { setCredentials(null); navigate("login"); }, [navigate]);
  useEffect(() => {
    function sync() { setView(readView()); setMobileOpen(false); }
    const handle = window.setTimeout(sync, 0);
    window.addEventListener("hashchange", sync);
    return () => { window.clearTimeout(handle); window.removeEventListener("hashchange", sync); };
  }, []);
  useEffect(() => {
    if (!credentials) return;
    const timer = window.setTimeout(expire, Math.max(0, Date.parse(credentials.session.expires_at) - Date.now()));
    return () => window.clearTimeout(timer);
  }, [credentials, expire]);

  const isAuth = view === "login" || view === "register" || view === "reset";
  const dashboard = view !== "welcome" && !isAuth;
  const stations = useApi<Station[]>(dashboard ? "/stations" : null, refresh);
  const station = stations.data?.find(item => item.id === selected) ?? stations.data?.[0];
  const stationQuery = station ? `?station_id=${station.id}` : "";
  const wantsLatest = ["overview", "map", "station", "forecast"].includes(view);
  const latest = useApi<Latest[]>(station && wantsLatest ? `/air-quality/latest${stationQuery}` : null, refresh);
  const freshness = useApi<Freshness>(station && wantsLatest ? `/air-quality/freshness${stationQuery}` : null, refresh);
  const historyDays = view === "history" ? days : 1;
  const historyStart = new Date(intervalEnd - historyDays * 86400000).toISOString();
  const historyEnd = new Date(intervalEnd).toISOString();
  const history = useApi<Observation[]>(station && ["history", "overview", "station", "event"].includes(view)
    ? `/historical${stationQuery}&start_at=${historyStart}&end_at=${historyEnd}&limit=5000` : null, refresh);
  const forecast = useApi<Forecast>(station && ["overview", "forecast"].includes(view) ? `/forecast${stationQuery}` : null, refresh);
  const anomaly = useApi<Anomaly>(station && ["overview", "events", "event"].includes(view) ? `/anomaly${stationQuery}` : null, refresh);
  const alerts = useApi<Alert[]>(station && ["overview", "alerts"].includes(view) ? `/alerts${stationQuery}` : null, refresh);
  const brief = useApi<Brief>(station && ["overview", "brief", "activity"].includes(view) ? `/brief${stationQuery}` : null, refresh);
  const attribution = useApi<Attribution>(station && ["overview", "insights"].includes(view) ? `/attribution${stationQuery}&horizon_hours=${view === "overview" ? 24 : horizon}` : null, refresh);

  if (isAuth) return <AccountForm key={view} mode={view} onLogin={(session, profile, onboarding) => {
    setCredentials({ session, profile });
    navigate(onboarding ? "personalize" : "overview");
  }} />;
  if (view === "welcome") return <Welcome />;

  const personalView = view === "saved" || view === "profile" || view === "personalize" || view === "alert-form";
  const [heading, description] = headings[view];
  const observation = latest.data?.[0];
  const stale = freshness.data?.status === "stale" || observation?.is_stale;
  const badge = freshness.data?.status === "no_data" ? "Belum ada data" : stale ? "Data tidak terkini" : observation ? "Data terkini" : null;
  const source = observation ? `${sourceLabel(observation.source)} ${formatTime(observation.recorded_at)}` : "";
  const series = history.data?.map(item => ({ time: item.recorded_at, value: item.pm25 })) ?? [];
  const forecasts = forecast.data?.forecasts.filter(point => point.horizon_hours <= (view === "overview" ? 24 : horizon)) ?? [];
  const forecastPoints = forecasts.map(point => ({ time: point.forecast_for, value: point.predicted_pm25 }));
  const horizonControl = <div className="tabs" aria-label="Horizon prakiraan">{horizons.map(value =>
    <button key={value} className={horizon === value ? "selected" : ""} aria-pressed={horizon === value} onClick={() => setHorizon(value)}>{value} jam</button>)}</div>;

  const monitoring = <Panel title="Kondisi udara terkini" subtitle={station?.name} className="monitor" action={badge && <span className={`pill ${stale ? "warn" : ""}`}>{badge}</span>}>
    <State {...latest} empty="Belum ada observasi untuk stasiun ini.">
      {observation && <><p className="value">{formatNumber(observation.pm25)} <small>µg/m³</small></p><p>PM2.5</p><footer>{source}<br />Umur data {formatNumber(observation.age_minutes)} menit</footer></>}
    </State>
    {freshness.error != null && <State error={freshness.error} />}
  </Panel>;

  const observedPoints = series.filter(point => point.value !== null);
  const singleObservation = observedPoints.length === 1 ? observedPoints[0] : undefined;

  const historyPanel = <Panel title="Tren PM2.5" subtitle={view === "history" ? "Observasi dalam rentang yang dipilih" : "Observasi 24 jam terakhir"} action={view === "overview" && <a className="form-link" href="#history">Lihat histori <ChevronRight size={15} /></a>}>
    <State {...history} empty="Belum ada observasi dalam rentang ini.">
      {singleObservation ? <div className="single-observation">
        <div><strong>{formatNumber(singleObservation.value)}</strong> <span>µg/m³</span><small>{formatTime(singleObservation.time)}</small></div>
        <p>Baru ada satu observasi dalam rentang ini. Grafik tren muncul setelah ada observasi tambahan.</p>
      </div> : series.length > 0 && <Chart points={series} />}
    </State>
  </Panel>;

  const forecastPanel = <Panel title="Perubahan PM2.5 yang diperkirakan" subtitle={forecast.data ? `Model ${forecast.data.model_version} · ${sourceLabel(forecast.data.source)} · Observasi ${formatTime(forecast.data.source_observed_at)}` : "Model prakiraan PM2.5"} action={view === "overview" && <a className="form-link" href="#forecast">Buka prakiraan <ChevronRight size={15} /></a>}>
    <State {...forecast} model empty="Prakiraan belum tersedia.">{forecastPoints.length > 0 && <Chart points={forecastPoints} forecast />}</State>
  </Panel>;

  const alertPanel = <Panel title="Peringatan stasiun" subtitle={station?.name} action={view === "alerts" && <a className="button primary" href="#alert-form"><Bell size={16} /> Buat alert</a>}>
    <State {...alerts} empty="Tidak ada peringatan aktif untuk stasiun ini.">
      {!!alerts.data?.length && <ul className="data-list">{alerts.data.map(item => <li key={item.id}><div><strong>{item.message}</strong><small>{formatTime(item.observed_at)} · {sourceLabel(item.source)}</small></div><span className={`pill ${item.severity === "critical" || item.severity === "high" ? "warn" : ""}`}>{severityLabels[item.severity]}</span></li>)}</ul>}
    </State>
  </Panel>;

  const anomalyPanel = <Panel title="Deteksi anomali" subtitle={station?.name} action={view === "events" && anomaly.data && <a className="button" href="#event">Lihat analisis</a>}>
    <State {...anomaly} model>{anomaly.data && <><span className={`pill ${anomaly.data.is_anomaly ? "warn" : ""}`}>{anomaly.data.is_anomaly ? "Anomali terdeteksi" : "Tidak ada anomali pada observasi ini"}</span>
      <dl><dt>PM2.5</dt><dd>{formatNumber(anomaly.data.pm25)} µg/m³</dd><dt>Rata-rata acuan</dt><dd>{formatNumber(anomaly.data.baseline_pm25)} µg/m³</dd><dt>Skor anomali</dt><dd>{formatNumber(anomaly.data.anomaly_score)}</dd></dl>
      {anomaly.data.is_stale && <p className="notice">Data tidak terkini.</p>}<small>{formatTime(anomaly.data.observed_at)} · {sourceLabel(anomaly.data.source)}</small></>}</State>
  </Panel>;

  const briefPanel = <Panel title={view === "activity" ? "Rekomendasi aktivitas" : "Ringkasan kualitas udara"} subtitle={station?.name} action={view === "overview" && <a className="form-link" href="#brief">Baca brief <ChevronRight size={15} /></a>}>
    <State {...brief}>{brief.data && <>
      {brief.data.data_status === "stale" && <p className="notice">Ringkasan berdasarkan data yang sudah tidak terkini.</p>}
      {brief.data.data_status === "no_data" && <p className="notice">Belum ada data observasi.</p>}
      <h3>{brief.data.summary.replace(` dari ${openMeteoSource}.`, ".").replaceAll(openMeteoSource, sourceLabel(openMeteoSource))}</h3><p>{brief.data.recommendation}</p><small>{formatTime(brief.data.generated_at)}{brief.data.source && ` ${sourceLabel(brief.data.source)}`}</small>
    </>}</State>
  </Panel>;

  const attributionPanel = <Panel title="Faktor yang memengaruhi prakiraan" subtitle={`Horizon ${view === "overview" ? 24 : horizon} jam`}>
    <State {...attribution} model>{attribution.data && <>
      <span className="pill">{attribution.data.model_attribution_available ? "Faktor model" : "Indikasi faktor (heuristik)"}</span>
      {attribution.data.predicted_pm25 !== null && <p>Prakiraan PM2.5 <strong>{formatNumber(attribution.data.predicted_pm25)} µg/m³</strong></p>}
      {attribution.data.factors.length ? <ul className="data-list">{attribution.data.factors.map(factor => <li key={factor.feature}>
        <div><strong>{factor.feature.replaceAll("_", " ")}</strong><small>{factor.rationale}</small></div>
        <span>{formatNumber(factor.contribution)}</span></li>)}</ul> : <State empty="Belum ada faktor yang tersedia." />}
      <small>Sumber {sourceLabel(attribution.data.source)}</small>
    </>}</State>
  </Panel>;

  const mapPanel = <Panel title="Lokasi stasiun" subtitle="Pilih penanda untuk melihat kondisi di lokasi itu." action={view === "overview" && <a className="form-link" href="#map">Buka peta <ChevronRight size={15} /></a>}>
    <StationMap stations={stations.data ?? noStations} selected={station?.id ?? null} onSelect={setSelected} />
  </Panel>;

  const metrics = <div className="metrics">
    <Metric icon={<Wind size={18} />} label="PM2.5 terkini" value={formatNumber(observation?.pm25)} level={metricLevel(observation?.pm25, 9.1, 35.5)} unit="µg/m³" />
    <Metric icon={<Gauge size={18} />} label="Indeks kualitas udara" value={formatNumber(observation?.aqi)} level={metricLevel(observation?.aqi, 51, 101)} unit="AQI" />
    <Metric icon={<Cloud size={18} />} label="PM10 terkini" value={formatNumber(observation?.pm10)} level={metricLevel(observation?.pm10, 55, 155)} unit="µg/m³" />
    <Metric icon={<Clock3 size={18} />} label="Umur observasi" value={formatNumber(observation?.age_minutes)} unit="menit" />
  </div>;

  const retryErrors = [stations.error, latest.error, freshness.error, history.error, forecast.error, anomaly.error, alerts.error, brief.error, attribution.error];
  const retryAt = Math.max(0, ...retryErrors.map(error => error instanceof ApiError && error.status === 429 ? (error.retryAt ?? 0) : 0));

  return <div className="shell">
    <aside className={`sidebar ${mobileOpen ? "open" : ""}`}>
      <a className="sidebar-brand" href="#welcome"><Brand /></a>
      <nav aria-label="Navigasi dashboard">
        {navigation.map(({ id, label, icon: Icon }) => {
          const active = view === id || (id === "map" && view === "station") || (id === "events" && view === "event") || (id === "alerts" && view === "alert-form");
          return <a key={id} href={`#${id}`} onClick={() => setMobileOpen(false)} aria-current={active ? "page" : undefined} className={active ? "active" : ""}><Icon size={17} />{label}</a>;
        })}
      </nav>
      <div className="sidebar-foot"><Wind size={17} /> AERIS Air Intelligence</div>
    </aside>
    <main className="workspace">
      <header className="topbar">
        <button className="menu-button" aria-label="Menu navigasi" aria-expanded={mobileOpen} onClick={() => setMobileOpen(open => !open)}><Menu size={20} /></button>
        <div className="breadcrumb"><span>Dashboard</span><ChevronRight size={15} /><strong>{navigation.find(item => item.id === view)?.label ?? "Detail"}</strong></div>
        <div className="top-actions">
          <StationPicker stations={stations.data ?? noStations} selected={station} loading={stations.loading}
            onSelect={id => { setSelected(id); setIntervalEnd(Date.now()); }} />
          <a href={credentials ? "#profile" : "#login"} className="button"><UserRound size={16} /><span>{credentials ? "Akun" : "Masuk"}</span></a>
        </div>
      </header>
      <div className="content">
        <div className="heading"><div><h1>{view === "station" && station ? station.name : heading}</h1><p>{description}</p></div>
          <button onClick={() => { if (Date.now() >= retryAt) { setIntervalEnd(Date.now()); setRefresh(value => value + 1); } }}><RefreshCw size={16} /> Perbarui</button>
        </div>
        {personalView ? credentials
          ? <><State {...stations}>{stations.data?.length ? <></> : undefined}</State><Personal key={view} view={view} station={station} token={credentials.session.access_token} profile={credentials.profile} onExpired={expire} onLogout={() => { setCredentials(null); navigate("overview"); }} onSelect={id => { setSelected(id); setIntervalEnd(Date.now()); navigate("station"); }} /></>
          : <Panel title="Masuk dengan akun AERIS" subtitle="Simpan lokasi dan atur preferensi peringatan."><a className="button primary" href="#login">Masuk <ArrowRight size={16} /></a></Panel>
          : <State {...stations} empty="Belum ada stasiun yang tersedia.">
            {station && <div className="stack">
              {view === "overview" && <>
                {metrics}
                <div className="overview-grid overview-panels">
                  <div className="stack">{monitoring}{briefPanel}</div>
                  <div className="stack">{historyPanel}{mapPanel}</div>
                </div>
                <div className="two-grid overview-details">{forecastPanel}{alertPanel}{anomalyPanel}{attributionPanel}</div>
              </>}
              {view === "map" && <div className="map-grid">{mapPanel}<div className="stack">{monitoring}<a href="#station" className="button primary">Detail stasiun <ArrowRight size={16} /></a></div></div>}
              {view === "station" && <><div className="overview-grid">{monitoring}<Panel title="Tentang stasiun"><dl><dt>Kode</dt><dd>{station.code}</dd><dt>Wilayah</dt><dd>{station.region.replaceAll("_", " ")}</dd><dt>Lintang</dt><dd>{station.latitude}</dd><dt>Bujur</dt><dd>{station.longitude}</dd><dt>AQI</dt><dd>{formatNumber(observation?.aqi)}</dd></dl></Panel></div>{historyPanel}</>}
              {view === "forecast" && <>{horizonControl}{metrics}{forecastPanel}<Panel title="Rincian prakiraan"><State {...forecast} model>{forecasts.length > 0 && <div className="table-wrap"><table><thead><tr><th>Horizon</th><th>Waktu</th><th>PM2.5 (µg/m³)</th></tr></thead><tbody>{forecasts.map(point => <tr key={point.horizon_hours}><td>{point.horizon_hours} jam</td><td>{formatTime(point.forecast_for)}</td><td>{formatNumber(point.predicted_pm25)}</td></tr>)}</tbody></table></div>}</State></Panel></>}
              {view === "alerts" && alertPanel}
              {(view === "brief" || view === "activity") && briefPanel}
              {view === "events" && <div className="map-grid">{mapPanel}{anomalyPanel}</div>}
              {view === "event" && <>{anomalyPanel}{historyPanel}</>}
              {view === "insights" && <>{horizonControl}{attributionPanel}</>}
              {view === "history" && <><div className="tabs" aria-label="Rentang histori">{[1, 7, 30].map(value => <button key={value} className={days === value ? "selected" : ""} aria-pressed={days === value} onClick={() => { setDays(value); setIntervalEnd(Date.now()); }}>{value === 1 ? "24 jam" : `${value} hari`}</button>)}</div>{historyPanel}
                <Panel title="Observasi historis" action={Boolean(history.data?.length) && <button aria-expanded={showTable} onClick={() => setShowTable(show => !show)}>{showTable ? "Tutup tabel" : "Buka tabel"}</button>}>
                  <State {...history} empty="Tidak ada observasi untuk rentang ini.">{Boolean(history.data?.length) && <><p>{history.data!.length} observasi{history.data!.length === 5000 ? " · batas 5.000 baris tercapai" : ""}</p>{showTable && <div className="table-wrap"><table><thead><tr><th>Waktu observasi</th><th>PM2.5 (µg/m³)</th><th>Sumber data</th></tr></thead><tbody>{history.data!.map(item => <tr key={item.id}><td>{formatTime(item.recorded_at)}</td><td>{formatNumber(item.pm25)}</td><td>{sourceLabel(item.source)}</td></tr>)}</tbody></table></div>}</>}</State>
                </Panel></>}
            </div>}
          </State>}
      </div>
    </main>
  </div>;
}

function StationPicker({ stations, selected, loading, onSelect }: {
  stations: Station[];
  selected?: Station;
  loading: boolean;
  onSelect: (id: number) => void;
}) {
  const details = useRef<HTMLDetailsElement>(null);
  const trigger = useRef<HTMLElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const words = query.toLocaleLowerCase("id").trim().split(/\s+/);
  const matches = stations.filter(station => {
    const searchable = `${station.name} ${station.region} ${station.code}`.replaceAll("_", " ").toLocaleLowerCase("id");
    return words.every(word => searchable.includes(word));
  });

  useEffect(() => {
    function closeOnOutsideClick(event: PointerEvent) {
      if (details.current?.open && event.target instanceof Node && !details.current.contains(event.target)) {
        details.current.open = false;
      }
    }
    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => document.removeEventListener("pointerdown", closeOnOutsideClick);
  }, []);

  function close() {
    if (details.current) details.current.open = false;
    trigger.current?.focus();
  }

  function choose(id: number) {
    onSelect(id);
    close();
  }

  return <details className="station-picker" ref={details} onToggle={event => {
    if (event.currentTarget.open) input.current?.focus();
    else setQuery("");
  }} onBlur={event => {
    if (event.relatedTarget instanceof Node && !event.currentTarget.contains(event.relatedTarget)) {
      event.currentTarget.open = false;
    }
  }} onKeyDown={event => {
    if (event.key === "Escape" && event.currentTarget.open) {
      event.preventDefault();
      close();
    }
  }}>
    <summary className="button station-trigger" ref={trigger} aria-label={selected ? `Cari lokasi. Stasiun aktif ${selected.name}` : "Cari lokasi"}>
      <Search size={16} /><span>{selected?.name ?? "Cari lokasi"}</span><ChevronDown size={14} />
    </summary>
    <div className="station-options">
      <form role="search" onSubmit={event => {
        event.preventDefault();
        if (matches.length === 1) choose(matches[0].id);
      }}>
        <label htmlFor="station-query" className="sr-only">Cari stasiun atau wilayah</label>
        <input id="station-query" ref={input} type="search" value={query} placeholder="Cari stasiun atau wilayah…" onChange={event => setQuery(event.target.value)} />
      </form>
      {matches.length ? <ul aria-label="Stasiun yang tersedia">
        {matches.map(station => <li key={station.id}>
          <button type="button" aria-current={station.id === selected?.id ? "true" : undefined} onClick={() => choose(station.id)}>
            <strong>{station.name}</strong>
            <small>{station.region.replaceAll("_", " ")}</small>
          </button>
        </li>)}
      </ul> : <p role="status">{loading ? "Memuat stasiun…" : stations.length ? "Lokasi ini belum tersedia di daftar stasiun." : "Belum ada stasiun yang tersedia."}</p>}
    </div>
  </details>;
}

const metricLevelLabels = { low: "Rendah", medium: "Sedang", high: "Tinggi" } as const;
type MetricLevel = keyof typeof metricLevelLabels;

function metricLevel(value: number | null | undefined, mediumFrom: number, highFrom: number): MetricLevel | undefined {
  if (value == null || !Number.isFinite(value) || value < 0) return undefined;
  if (value >= highFrom) return "high";
  if (value >= mediumFrom) return "medium";
  return "low";
}

function Metric({ icon, label, value, unit, level }: {
  icon: ReactNode; label: string; value: string; unit: string; level?: MetricLevel;
}) {
  return <div className="metric" data-level={level}>
    <div className="metric-header">
      <span className="metric-icon">{icon}</span>
      {level && <span className="metric-level">{metricLevelLabels[level]}</span>}
    </div>
    <p>{label}</p>
    <strong>{value} <small>{unit}</small></strong>
  </div>;
}

const creators = [
  { name: "Hanifah Nur Mawaddah", github: "", email: "", linkedin: "" },
  { name: "Mohammad Geisar Rampan", github: "", email: "", linkedin: "" },
];

function Welcome() {
  useEffect(() => {
    const section = window.location.hash.slice(1);
    if (["welcome", "fitur", "tujuan"].includes(section)) {
      document.getElementById(section)?.scrollIntoView({ behavior: "instant" });
    }
  }, []);

  return <main className="welcome">
    <header className="welcome-bar">
      <a href="#welcome"><Brand /></a>
      <nav className="welcome-nav" aria-label="Navigasi landing page">
        <a href="#welcome">Home</a>
        <a href="#fitur">Fitur</a>
        <a href="#tujuan">Tujuan</a>
      </nav>
      <div className="actions">
        <a className="button" href="#login">Masuk</a>
        <a className="button primary welcome-dashboard" href="#overview">Buka dashboard <ArrowRight size={16} /></a>
      </div>
    </header>
    <section id="welcome" className="hero"><div><p className="eyebrow"><Wind size={17} /> AIR INTELLIGENCE</p><h1>Udara berubah,<br />tetap selangkah<br />lebih siap.</h1><p className="hero-copy">Kenali kualitas udara di sekitarmu lewat observasi PM2.5, prakiraan, dan ringkasan yang bisa kamu baca setiap hari.</p>
      <div className="actions"><a className="button primary" href="#overview">Jelajahi dashboard <ArrowRight size={17} /></a><a className="button" href="#register">Buat akun</a></div></div>
      <div className="hero-visual" aria-hidden="true"><div className="orbit one" /><div className="orbit two" /><div className="orbit three" /><Wind className="hero-wind" size={150} strokeWidth={1.15} /><span className="hero-dot dot-one" /><span className="hero-dot dot-two" /><span className="hero-dot dot-three" /></div>
    </section>
    <section id="fitur" className="landing-features"><h2>Pahami udara di sekitarmu</h2><div className="cards">
      <Panel title="Pantau stasiun"><MapPin size={22} /><p>Lihat observasi terbaru, sumber data, dan status kesegarannya.</p></Panel>
      <Panel title="Lihat prakiraan"><ChartNoAxesCombined size={22} /><p>Ikuti perubahan PM2.5 yang diperkirakan hingga 48 jam ke depan.</p></Panel>
      <Panel title="Simpan lokasi favorit"><Bookmark size={22} /><p>Kelola stasiun pilihan dan preferensi peringatan dalam satu akun.</p></Panel>
    </div></section>
    <section id="tujuan" className="landing-features" aria-labelledby="purpose-heading">
      <h2 id="purpose-heading">Tujuan AERIS</h2>
      <div className="cards">
        <Panel title="Permudah akses data udara">
          <LayoutDashboard size={22} aria-hidden="true" />
          <p>Bantu warga Jakarta menemukan informasi kualitas udara per wilayah dalam satu tempat.</p>
        </Panel>
        <Panel title="Bantu pahami kondisi udara">
          <Wind size={22} aria-hidden="true" />
          <p>Jelaskan kadar PM2.5, sumber data, dan waktu pembaruan dengan bahasa yang mudah dipahami.</p>
        </Panel>
        <Panel title="Dukung rencana aktivitas">
          <Clock3 size={22} aria-hidden="true" />
          <p>Bantu warga mempertimbangkan waktu beraktivitas di luar lewat prakiraan dan ringkasan kualitas udara.</p>
        </Panel>
      </div>
    </section>
    <footer className="welcome-footer" aria-labelledby="creators-heading">
      <h2 id="creators-heading">Dibuat oleh</h2>
      <ul className="creator-list">
        {creators.map(creator => {
          const links = [
            { label: "GitHub", href: creator.github },
            { label: "Email", href: creator.email ? `mailto:${creator.email}` : "" },
            { label: "LinkedIn", href: creator.linkedin },
          ].filter(link => link.href);

          return <li key={creator.name}>
            <strong>{creator.name}</strong>
            {links.length > 0 && <ul className="creator-links">
              {links.map(link => <li key={link.label}>
                <a href={link.href} aria-label={`${link.label} ${creator.name}`}>{link.label}</a>
              </li>)}
            </ul>}
          </li>;
        })}
      </ul>
    </footer>
  </main>;
}
