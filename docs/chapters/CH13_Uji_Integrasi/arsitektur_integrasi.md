# Arsitektur Integrasi Sistem Kelas 5A & 5C (Chapter 13)

**PIC / Lead Integrasi:** Febri (Kelas 5A)

---

## 1. Alur Data End-to-End Lintas Kelas

```mermaid
flowchart LR
    subgraph K5A["KELAS 5A (Edge & TinyML)"]
        D2["Dataset D2\n(CH04 — Putra)"]
        PY["Training & Anti-Leakage\n(CH05–CH06 — Putra)"]
        EXP["Ekspor Bobot Otomatis\ntools/ekspor_bobot.py"]
        ESP["ESP32-S3 N16R8\nRust #![no_std] + esp-hal\n(CH07 — Febri)"]
        REP["Streaming Replay Serial\nmode='replay'\n(CH08 — Febri)"]
        OTAC["OTA Client 10-State\nDual-Slot A/B + LED Versi\n(CH10 — Febri)"]

        D2 --> PY --> EXP --> ESP
        D2 --> REP --> ESP
        OTAC <--> ESP
    end

    subgraph K5C["KELAS 5C (MQTT, Cloud, OTA Server & PDF)"]
        MQTT["Broker MQTT & Kontrak\n(CH09 — Boy)"]
        ING["Cloud Ingestion\n& Validasi Skema\n(CH11 — Boy)"]
        DB[("Database\n(CH11 — Boy)")]
        DASH["Dashboard Status & Versi\n(CH11 — Boy)"]
        OTAS["OTA Server & Registri\n(CH10 — Boy)"]
        PDF["Statistik & Laporan PDF\n(CH12 — Mel)"]

        MQTT --> ING --> DB --> DASH
        OTAS <--> MQTT
        DB --> PDF
    end

    ESP -- "Telemetri (mode: replay)\n& Status/ACK OTA" --> MQTT
    MQTT -- "Manifes & Chunk Base64" --> OTAC
    OTAC -- "Indikator Visual Fisik" --> LED["LED RGB Onboard\n(Perlu Verifikasi Pin)"]
    DASH -. "Kesesuaian Versi FW" .-> OTAC
    PDF -. "Data Nyata I2–I4" .-> K5A
```

---

## 2. Catatan Deviasi Teknis: Mode Replay vs Live Sensor

Sesuai kondisi perangkat keras aktual proyek (rujukan: [`docs/KEPUTUSAN_TEKNIS.md`](../../KEPUTUSAN_TEKNIS.md) dan [`docs/chapters/CH08_Replay_Live/batasan_live.md`](../CH08_Replay_Live/batasan_live.md)):
1. Perangkat yang digunakan **hanya `ESP32-S3-WROOM-1-N16R8`** (16 MB Flash, 8 MB Octal PSRAM) dengan firmware Rust bare-metal `#![no_std]` (`esp-hal ~1.2.2`, tanpa ESP-IDF).
2. **Tidak tersedia sensor gas fisik, ADS1115, maupun ADC eksternal** pada setup saat ini.
3. Oleh karena itu:
   - Seluruh telemetri pengujian integrasi (`I2`–`I6`) yang memakai data rekaman **Dataset D2** wajib membawa penanda eksplisit **`mode: "replay"`**.
   - **Replay tidak boleh dilabeli sebagai `live_sensor`** dan tidak boleh ada klaim pembacaan ADC fisik.
   - Pengujian perangkat fisik tetap dibedakan secara tegas dari simulasi host maupun payload sintetis `I1`.
   - Substitusi persyaratan *live sensor* dan *self-test* ADC pasca-OTA dicatat sebagai **`NEEDS_APPROVAL`** untuk dikonsultasikan dan disetujui dosen pengampu.
