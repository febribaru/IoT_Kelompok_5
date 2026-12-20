-- Migrasi 002: Penambahan tabel audit_penerimaan & indeks penyaring (synthetic, mode, di_luar_rentang)
-- Idempoten untuk migrasi database versi awal tanpa menghapus data yang sudah tersimpan.

CREATE TABLE IF NOT EXISTS audit_penerimaan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_terima TEXT NOT NULL,
    device_id TEXT NOT NULL,
    topik TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('diterima', 'ditolak', 'duplikat')),
    synthetic INTEGER NOT NULL DEFAULT 0 CHECK (synthetic IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_inf_device_ts ON telemetri_inference(device_id, ts_efektif);
CREATE INDEX IF NOT EXISTS idx_inf_filter ON telemetri_inference(synthetic, mode, di_luar_rentang, ts_efektif);
CREATE INDEX IF NOT EXISTS idx_audit_ts_status ON audit_penerimaan(ts_terima, status, synthetic);
