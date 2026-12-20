# Cloud (Chapter 11 — Boy 5C)

Lokasi kode ingestion, skema database, migrasi, kueri contoh, dan dashboard pemantauan D1–D6.

| Folder | Isi |
|---|---|
| [`ingestion/`](./ingestion/) | Layanan subscriber MQTT, validasi deklaratif `V1–V8`, surat mati, deduplikasi DB, sanitasi teks |
| [`database/`](./database/) | Skema SQLite (`skema.sql`), migrasi, contoh kueri agregasi berfilter `synthetic = 0`, dokumentasi indeks & backup |
| [`dashboard/`](./dashboard/) | Web dashboard operasional D1–D6 dan API `/api/dashboard` |

Jangan pernah meng-commit kredensial cloud, token, file `.env`, atau database runtime (`*.db`). Gunakan `.env.example` sebagai template lokal.
