export type Station = { id: number; code: string; name: string; region: string; latitude: number; longitude: number };
export type Observation = { id: number; station_id: number; pm25: number | null; pm10: number | null; aqi: number | null; source: string; recorded_at: string };
export type Latest = Observation & { age_minutes: number; is_stale: boolean };
export type DataStatus = "fresh" | "stale" | "no_data";
export type Freshness = { status: DataStatus; age_minutes: number | null; is_stale: boolean };
export type ForecastPoint = { horizon_hours: number; forecast_for: string; predicted_pm25: number };
export type Forecast = { forecasts: ForecastPoint[]; model_version: string; source: string; source_observed_at: string };
export type Anomaly = { is_anomaly: boolean; anomaly_score: number; baseline_pm25: number; pm25: number; is_stale: boolean; observed_at: string; source: string };
export type Severity = "medium" | "high" | "critical";
export type Alert = { id: string; severity: Severity | "low"; message: string; observed_at: string; source: string };
export type Brief = { summary: string; recommendation: string; data_status: DataStatus; source: string | null; generated_at: string };
export type Attribution = { predicted_pm25: number | null; model_attribution_available: boolean; factors: { feature: string; direction: string; contribution: number; rationale: string }[]; source: string };
export type User = { email: string; role: string; created_at: string };
export type Preference = { station_id: number; is_favorite: boolean; display_order: number; station: Station };
export type Subscription = { station_id: number; minimum_severity: Severity; enabled: boolean; station: Station };
export type Session = { access_token: string; expires_at: string };

const configuredUrl = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");
const base = configuredUrl ? (configuredUrl.endsWith("/api") ? configuredUrl : `${configuredUrl}/api`) : "/aeris-api";

export class ApiError extends Error {
  constructor(public status: number, message: string, public requestId?: string, public retryAt?: number) {
    super(message);
  }
}

let rateLimitError: ApiError | undefined;

export async function api<T>(path: string, options: RequestInit & { token?: string } = {}): Promise<T> {
  if (rateLimitError?.retryAt && Date.now() < rateLimitError.retryAt) throw rateLimitError;
  const { token, ...init } = options;
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  const requestId = globalThis.crypto?.randomUUID?.();
  if (requestId) headers.set("X-Request-ID", requestId);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(base + path, { ...init, headers, cache: "no-store" });
  if (!response.ok) {
    const info = await response.json().catch(() => null);
    const reset = response.headers.get("X-RateLimit-Reset");
    const seconds = response.headers.get("Retry-After");
    const retryAt = seconds && Number.isFinite(Number(seconds)) ? Date.now() + Number(seconds) * 1000
      : reset && Number.isFinite(Number(reset)) ? Number(reset) * 1000 : undefined;
    const error = new ApiError(response.status, typeof info?.detail === "string" ? info.detail : "",
      response.headers.get("X-Request-ID") || requestId, retryAt);
    if (error.status === 429) rateLimitError = error;
    throw error;
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function errorMessage(error: unknown, model = false) {
  if (!(error instanceof ApiError)) return "API belum bisa dihubungi. Periksa koneksi dan jalankan ulang bila perlu.";
  const messages: Record<number, string> = {
    401: "Email atau kata sandi salah, atau sesi perlu diperbarui.",
    403: "Akun ini tidak memiliki akses.",
    404: "Stasiun atau data yang diminta tidak ditemukan.",
    409: "Email ini sudah terdaftar.",
    422: "Periksa kembali input yang kamu masukkan.",
    429: error.retryAt ? `Terlalu banyak permintaan. Coba lagi setelah ${formatTime(new Date(error.retryAt).toISOString())}.` : "Terlalu banyak permintaan. Tunggu sebelum mencoba lagi.",
    503: model ? "Model menunggu histori data live yang cukup." : "Layanan sementara belum siap.",
  };
  return messages[error.status] ?? "Terjadi gangguan saat membaca API.";
}

export function formatTime(value: string) {
  return new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Jakarta" }).format(new Date(value)) + " WIB";
}
export function formatNumber(value: number | null | undefined) {
  return value == null ? "—" : new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 }).format(value);
}
