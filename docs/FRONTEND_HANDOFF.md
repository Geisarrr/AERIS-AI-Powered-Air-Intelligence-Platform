# AERIS Frontend Handoff

## Tujuan

Bangun dashboard web untuk memantau, memahami, dan memprediksi PM2.5 per stasiun. Frontend hanya mengonsumsi REST API AERIS; jangan membaca Parquet V3.3, PostgreSQL, Redis, atau Open-Meteo langsung dari browser.

`Subscription alert` bukan fitur pembayaran. Fitur ini adalah preferensi opt-in: pengguna memilih stasiun dan tingkat alert PM2.5 minimum yang ingin diikuti. Belum ada payment, paket berbayar, email, WhatsApp, atau push notification.

## Konfigurasi API

Simpan base URL pada environment frontend:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

Untuk production, nilainya adalah URL API HTTPS, misalnya `https://api.aeris.example.com/api`.

Gunakan satu API client terpusat yang:

- Mengirim `Accept: application/json`.
- Menambahkan `Authorization: Bearer <access_token>` hanya pada endpoint yang memerlukan login.
- Mengirim `X-Request-ID` UUID baru per request dan menyimpan ID dari respons untuk debugging.
- Menangani respons non-2xx secara konsisten.

Jangan menyimpan bearer token di `localStorage`. Untuk MVP gunakan state sesi di memori; bila login persisten dibutuhkan, implementasikan BFF Next.js dengan cookie `HttpOnly` setelah flow refresh token tersedia di backend.

## Prioritas halaman

### 1. Dashboard PM2.5

Halaman utama harus memuat:

- Selector stasiun dari `GET /stations`.
- Nilai PM2.5 terkini, AQI, sumber data, waktu observasi, dan badge freshness.
- Grafik historis PM2.5.
- Grafik forecast untuk horizon 1, 6, 12, 24, dan 48 jam saat tersedia.
- Alert aktif, status anomaly, brief, dan faktor attribution.

Setelah pengguna memilih stasiun, request data dapat dipanggil paralel. Gunakan hasil parsial: kegagalan forecast tidak boleh membuat kartu PM2.5 terkini atau histori hilang.

### 2. Riwayat stasiun

Sediakan rentang waktu dan grafik garis PM2.5. Kirim waktu filter dalam ISO-8601 ber-offset UTC, misalnya `2026-09-16T00:00:00Z`.

### 3. Login dan akun

Sediakan register, login, profil aktif, logout lokal, serta halaman pengaturan. Password register minimal 12 karakter.

### 4. Pengaturan personal

Pengguna login dapat:

- Menandai/menghapus stasiun favorit dan menyusun `display_order`.
- Menyalakan/mematikan alert untuk stasiun tertentu.
- Memilih `medium`, `high`, atau `critical` sebagai minimum severity alert.

## Endpoint utama

Semua path berikut relatif terhadap `NEXT_PUBLIC_API_URL`.

| Kebutuhan UI | Endpoint | Auth | Catatan UI |
| --- | --- | --- | --- |
| Daftar stasiun | `GET /stations` | Tidak | Gunakan sebagai selector dan metadata stasiun. |
| PM2.5 terbaru | `GET /air-quality/latest?station_id={id}` | Tidak | Tampilkan `pm25`, `aqi`, `source`, `recorded_at`, `age_minutes`, dan `is_stale`. |
| Freshness | `GET /air-quality/freshness?station_id={id}` | Tidak | Gunakan `status`, `is_stale`, dan `stale_after_minutes` untuk badge data. |
| Historis | `GET /historical?station_id={id}&start_at={ISO}&end_at={ISO}&limit=500` | Tidak | Data ascending; default batas backend 500, maksimum 5.000. |
| Forecast PM2.5 | `GET /forecast?station_id={id}` | Tidak | Respons memiliki array `forecasts` dengan `horizon_hours`, `forecast_for`, dan `predicted_pm25`. |
| Anomaly PM2.5 | `GET /anomaly?station_id={id}` | Tidak | Tampilkan `is_anomaly`, `anomaly_score`, `baseline_pm25`, dan `is_stale`. |
| Alert aktif | `GET /alerts?station_id={id}` | Tidak | Tampilkan severity, pesan, PM2.5, waktu observasi, dan source. |
| Brief | `GET /brief?station_id={id}` | Tidak | Tampilkan `summary`, `recommendation`, dan `data_status`. |
| Attribution | `GET /attribution?station_id={id}&horizon_hours=24` | Tidak | Horizon hanya `1`, `6`, `12`, `24`, atau `48`. |
| Register | `POST /auth/register` | Tidak | JSON `{ "email", "password" }`; akun baru selalu `viewer`. |
| Login | `POST /auth/token` | Tidak | Form URL encoded `username` (email) dan `password`; respons memberi bearer token. |
| Profil aktif | `GET /auth/me` | Bearer | Sumber role dan data profil UI. |
| Favorit stasiun | `GET|PUT /users/me/preferences` | Bearer | `PUT` adalah upsert dengan `station_id`, `is_favorite`, `display_order`. |
| Hapus favorit | `DELETE /users/me/preferences/{station_id}` | Bearer | Hanya milik user aktif. |
| Preference alert | `GET|PUT /users/me/alert-subscriptions` | Bearer | `PUT`: `station_id`, `minimum_severity`, `enabled`. |
| Hapus preference alert | `DELETE /users/me/alert-subscriptions/{station_id}` | Bearer | Menghapus aturan alert stasiun tersebut. |

Dokumen response paling mutakhir tersedia di Swagger: `http://localhost:8000/docs` saat development.

## State dan perilaku wajib

| Kondisi backend | Perilaku frontend |
| --- | --- |
| `freshness.is_stale === true` atau `status === "stale"` | Tampilkan badge “Data tidak terkini”, umur data, dan jangan memberi kesan real-time. |
| `freshness.status === "no_data"` | Tampilkan empty state, bukan angka nol. |
| Forecast/anomaly `503` | Tampilkan “Model menunggu histori data live yang cukup”; tetap tampilkan monitoring/historis. |
| `brief.data_status === "stale"` | Tampilkan brief dengan peringatan stale. |
| `attribution.model_attribution_available === false` | Labeli sebagai “indikasi faktor (heuristik)”, bukan penjelasan SHAP/model final. |
| `401` | Bersihkan sesi lokal dan arahkan ke login. |
| `403` | Sembunyikan kontrol yang tidak sesuai role dan tampilkan pesan izin. |
| `404` | Stasiun tidak ditemukan; kembalikan selector ke stasiun valid. |
| `422` | Tampilkan kesalahan input/filter di dekat kontrol terkait. |
| `429` | Hormati header `X-RateLimit-Reset`; hindari retry agresif. |

Tampilkan tanggal/waktu untuk pengguna dalam zona `Asia/Jakarta`, tetapi kirim dan simpan parameter API dalam UTC ISO-8601. `source` harus terlihat pada detail data agar pengguna dapat membedakan data historis dan nowcast model.

## Hak akses

- `viewer`: membaca dashboard dan mengelola preference miliknya.
- `analyst`: hak `viewer` serta menulis observasi kualitas udara.
- `admin`: hak `analyst`, mengelola stasiun, dan mengubah role user.

Pada MVP, admin panel tidak perlu menjadi prioritas. Sembunyikan kontrol tulis untuk `viewer`; endpoint tetap menjadi sumber otoritas akhir karena backend akan menolak request tidak berizin.

## Kriteria selesai frontend MVP

- Dashboard tetap berguna saat forecast/anomaly belum tersedia.
- Nilai PM2.5 terkini selalu menampilkan source dan freshness.
- Pengguna dapat login dan menyimpan favorit serta preference alert miliknya.
- Tidak ada konsep checkout, payment, atau pricing dalam UI.
- Error API memiliki empty/error state yang ramah pengguna, bukan raw JSON.
- Tidak ada akses browser langsung ke database, Redis, model file, atau dataset Parquet.
