"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Bell, Bookmark, LogOut, MapPin, UserCircle, Wind } from "lucide-react";
import { api, ApiError, formatTime, type Preference, type Session, type Severity, type Station, type Subscription, type User } from "./api-client";
import { Brand, Panel, State } from "./ui";
import { useApi } from "./use-api";

export type AuthPage = "login" | "register" | "reset";

export function AccountForm({ mode, onLogin }: { mode: AuthPage; onLogin: (session: Session, profile: User, onboarding: boolean) => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>();
  const [registered, setRegistered] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = String(fields.get("email")).trim();
    const password = String(fields.get("password"));
    setPending(true);
    setError(undefined);
    try {
      if (mode === "register" && !registered) {
        await api<User>("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) });
        setRegistered(true);
      }
      const session = await api<Session>("/auth/token", {
        method: "POST", body: new URLSearchParams({ username: email, password }),
      });
      const profile = await api<User>("/auth/me", { token: session.access_token });
      onLogin(session, profile, mode === "register");
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return <main className="auth-shell">
    <aside className="auth-aside"><a href="#welcome"><Brand /></a>
      <div><Wind size={48} strokeWidth={1.25} /><h1>Kenali udaramu.<br />Rencanakan harimu.</h1><p>Pantau kualitas udara dan pahami perubahan PM2.5 di stasiun pilihanmu.</p></div>
    </aside>
    <section className="auth-main">
      <a className="back-link" href="#overview"><ArrowLeft size={16} /> Kembali ke dashboard</a>
      <h1>{mode === "login" ? "Masuk ke AERIS" : mode === "register" ? "Buat akun AERIS" : "Lupa kata sandi?"}</h1>
      {mode === "reset" ? <><p>Pemulihan kata sandi belum tersedia. Hubungi pengelola AERIS untuk bantuan akses akun.</p><a className="button primary" href="#login">Kembali ke halaman masuk</a></> : <>
        <p>{mode === "register" ? "Simpan stasiun favorit dan atur peringatan kualitas udara." : "Masuk untuk mengelola lokasi dan peringatanmu."}</p>
        <form onSubmit={submit} className="form">
          <label>Email<input name="email" type="email" placeholder="nama@email.com" maxLength={320} required autoComplete="email" readOnly={registered} /></label>
          <label>Kata sandi<input name="password" type="password" placeholder={mode === "register" ? "Minimal 12 karakter" : "Masukkan kata sandi"} minLength={mode === "register" ? 12 : undefined} maxLength={256} required autoComplete={mode === "register" ? "new-password" : "current-password"} /></label>
          {mode === "login" && <a href="#reset" className="form-link">Lupa kata sandi?</a>}
          {registered && error != null && <p className="notice">Akun berhasil dibuat. Masuk untuk melanjutkan.</p>}
          {error != null && <State error={error} />}
          <button className="primary" disabled={pending}>{pending ? "Memproses…" : mode === "login" || registered ? "Masuk" : "Buat akun"}<ArrowRight size={16} /></button>
        </form>
        <p>{mode === "login" ? "Belum punya akun?" : "Sudah punya akun?"} <a className="form-link" href={mode === "login" ? "#register" : "#login"}>{mode === "login" ? "Daftar" : "Masuk"}</a></p>
      </>}
    </section>
  </main>;
}

export function Personal({ view, station, token, profile, onLogout, onExpired, onSelect }: {
  view: "saved" | "profile" | "personalize" | "alert-form";
  station?: Station; token: string; profile: User; onLogout: () => void; onExpired: () => void; onSelect: (id: number) => void;
}) {
  const [version, setVersion] = useState(0);
  const prefs = useApi<Preference[]>(view === "saved" || view === "personalize" ? "/users/me/preferences" : null, version, token);
  const subscriptions = useApi<Subscription[]>(view === "alert-form" ? "/users/me/alert-subscriptions" : null, version, token);
  const [pending, setPending] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState<unknown>();
  const expired = [prefs.error, subscriptions.error].some(failure => failure instanceof ApiError && (failure as ApiError).status === 401);
  useEffect(() => {
    if (expired) onExpired();
  }, [expired, onExpired]);
  if (expired) return <State empty="Sesi berakhir. Membuka halaman masuk…" />;

  async function mutate(path: string, method: string, body?: object) {
    setPending(true);
    setError(undefined);
    setFeedback("");
    try {
      await api(path, { method, token, body: body === undefined ? undefined : JSON.stringify(body) });
      setVersion(value => value + 1);
      setFeedback(method === "DELETE" ? "Pengaturan dihapus." : "Pengaturan disimpan.");
    } catch (failure) {
      if (failure instanceof ApiError && (failure as ApiError).status === 401) onExpired();
      else setError(failure);
    } finally {
      setPending(false);
    }
  }

  const current = subscriptions.data?.find(item => item.station_id === station?.id);
  const favorite = prefs.data?.find(item => item.station_id === station?.id && item.is_favorite);
  const feedbackView = <>{feedback && <p className="notice" role="status">{feedback}</p>}{error != null && <State error={error} />}</>;

  if (view === "profile") return <Panel title="Informasi akun" className="narrow">
    <div className="profile-avatar"><UserCircle size={32} /></div>
    <dl><dt>Email</dt><dd>{profile.email}</dd><dt>Peran</dt><dd>{profile.role}</dd><dt>Terdaftar</dt><dd>{formatTime(profile.created_at)}</dd></dl>
    <button onClick={onLogout}><LogOut size={16} /> Keluar</button>
  </Panel>;

  if (view === "alert-form") return <Panel title="Aturan peringatan" subtitle="Pilih stasiun di bagian atas dashboard, lalu atur tingkat minimum." className="narrow">
    <State {...subscriptions} empty="Pilih stasiun untuk membuat aturan.">
      {station && subscriptions.data ? <form key={`${station.id}-${version}`} className="form" onSubmit={event => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        void mutate("/users/me/alert-subscriptions", "PUT", {
          station_id: station.id, minimum_severity: fields.get("severity") as Severity, enabled: fields.has("enabled"),
        });
      }}>
        <p className="row-title"><MapPin size={17} />{station.name}</p>
        <label>Tingkat minimum<select name="severity" defaultValue={current?.minimum_severity ?? "medium"}><option value="medium">Sedang</option><option value="high">Tinggi</option><option value="critical">Kritis</option></select></label>
        <label className="checkbox"><input type="checkbox" name="enabled" defaultChecked={current?.enabled ?? true} />Aktifkan aturan</label>
        <div className="actions"><button className="primary" disabled={pending}><Bell size={16} /> Simpan aturan</button>{current && <button type="button" disabled={pending} onClick={() => void mutate(`/users/me/alert-subscriptions/${station.id}`, "DELETE")}>Hapus aturan</button>}</div>
        <small>Aturan ini disimpan sebagai preferensi akun. Pengiriman email, WhatsApp, dan push belum tersedia.</small>
      </form> : undefined}
    </State>{feedbackView}
  </Panel>;

  return <div className="stack">
    <Panel title={view === "personalize" ? "Pilih lokasi yang ingin dipantau" : "Stasiun favorit"} subtitle="Gunakan pemilih stasiun di bagian atas untuk menambahkan lokasi.">
      <State {...prefs} empty="Pilih stasiun untuk menyimpannya ke favorit.">
        {station && prefs.data ? <div className="actions"><span className="row-title"><MapPin size={17} />{station.name}</span>
          <button className="primary" disabled={pending || Boolean(favorite)} onClick={() => void mutate("/users/me/preferences", "PUT", { station_id: station.id, is_favorite: true, display_order: Math.min(1000, Math.max(-1, ...prefs.data!.map(item => item.display_order)) + 1) })}>
            <Bookmark size={16} />{favorite ? "Tersimpan" : "Simpan stasiun"}
          </button></div> : undefined}
      </State>{feedbackView}
      {view === "personalize" && <a className="button" href="#overview">Lanjut ke dashboard <ArrowRight size={16} /></a>}
    </Panel>
    {view === "saved" && <div className="cards">
      {prefs.data?.filter(item => item.is_favorite).sort((a, b) => a.display_order - b.display_order).map(item => <Panel key={item.station_id} title={item.station.name} subtitle={item.station.code}>
        <form key={item.display_order} className="form" onSubmit={event => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          void mutate("/users/me/preferences", "PUT", { station_id: item.station_id, is_favorite: true, display_order: Number(fields.get("order")) });
        }}><label>Urutan tampil<input name="order" type="number" min="0" max="1000" defaultValue={item.display_order} required /></label>
          <div className="actions"><button disabled={pending}>Simpan urutan</button><button type="button" disabled={pending} onClick={() => void mutate(`/users/me/preferences/${item.station_id}`, "DELETE")}>Hapus</button></div>
        </form><button className="primary" onClick={() => onSelect(item.station_id)}>Buka stasiun <ArrowRight size={16} /></button>
      </Panel>)}
      {prefs.data && !prefs.data.some(item => item.is_favorite) && <State empty="Belum ada lokasi tersimpan." />}
    </div>}
  </div>;
}
