# Backend production AERIS

## Yang sudah diproteksi

- JWT HS256 dengan password Argon2; seluruh akun baru selalu `viewer`.
- Role `viewer`, `analyst`, dan `admin`. Hanya `admin` dapat mengubah role dan master station; `admin` atau `analyst` dapat menulis observasi.
- Preferensi stasiun dan subscription alert per user disimpan di PostgreSQL melalui `/api/users/me/preferences` dan `/api/users/me/alert-subscriptions`.
- Redis menyediakan cache monitoring dan fixed-window rate limit. Jika Redis gagal, API tetap melayani request, tetapi tanpa cache/rate limit.
- Log request JSON dengan `X-Request-ID`, waktu proses, header rate limit, serta readiness `/api/health` untuk PostgreSQL dan Redis.

## Jalankan produksi

1. Pastikan artefak model PM2.5 tersedia pada `ml/models/` di server.
2. Salin `.env.production.example` menjadi `.env.production`, isi password database, URL frontend HTTPS, nama image GHCR, dan `JWT_SECRET_KEY` unik (minimal 32 karakter).
3. Jalankan `docker compose --env-file .env.production -f docker-compose.production.yml pull` lalu `docker compose --env-file .env.production -f docker-compose.production.yml up -d`.
4. Letakkan API di belakang reverse proxy/load balancer HTTPS. Secara default API hanya bind ke `127.0.0.1:8000`.
5. Daftarkan akun admin sebagai viewer melalui `/api/auth/register`, lalu dari shell server yang tepercaya jalankan `docker compose --env-file .env.production -f docker-compose.production.yml exec backend python scripts/promote_user.py admin@example.com`.

Service `migrate` menjalankan `alembic upgrade head` lebih dulu; backend dan worker ingestion baru berjalan bila migrasi berhasil. Untuk rollback aplikasi, gunakan tag image sebelumnya. Jangan melakukan downgrade database otomatis.

## Kontrak auth utama

- `POST /api/auth/register` — body email/password (password minimal 12 karakter).
- `POST /api/auth/token` — form `username` (email) dan `password`; menerima `access_token` bearer.
- `GET /api/auth/me` — profil user aktif.
- `PUT /api/auth/users/{user_id}/role` — admin saja.
- `GET|PUT|DELETE /api/users/me/preferences[/{station_id}]` — preferensi stasiun milik user sendiri.
- `GET|PUT|DELETE /api/users/me/alert-subscriptions[/{station_id}]` — minimum severity `medium`, `high`, atau `critical`.

Subscription ini menyimpan aturan personal untuk dipakai endpoint/worker alert. Pengiriman email, WhatsApp, atau push notification belum diaktifkan karena membutuhkan penyedia pesan dan kredensial yang belum dipilih.
