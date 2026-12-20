-- Contoh kueri agregasi basis data Platform 5C (untuk koordinasi dengan Mel — Chapter 12)
-- Seluruh kueri laporan akhir WAJIB menyaring `synthetic = 0` dan `di_luar_rentang = 0`.

-- 1. Penghitung kesehatan penerimaan per jam & perangkat
SELECT
    strftime('%Y-%m-%dT%H:00:00Z', ts_terima) AS jam_utc,
    device_id,
    SUM(CASE WHEN status = 'diterima' THEN 1 ELSE 0 END) AS diterima,
    SUM(CASE WHEN status = 'ditolak' THEN 1 ELSE 0 END) AS ditolak,
    SUM(CASE WHEN status = 'duplikat' THEN 1 ELSE 0 END) AS duplikat
FROM audit_penerimaan
WHERE synthetic = 0
GROUP BY jam_utc, device_id
ORDER BY jam_utc, device_id;

-- 2. Sebaran hasil inferensi D2 replay (tanpa data sintetis / luar rentang)
SELECT
    device_id,
    mode,
    label,
    COUNT(*) AS frekuensi,
    AVG(latensi_inferensi_us) AS rata_latensi_inf_us
FROM telemetri_inference
WHERE synthetic = 0
  AND di_luar_rentang = 0
  AND mode = 'replay'
GROUP BY device_id, mode, label
ORDER BY device_id, frekuensi DESC;

-- 3. Kelatenan ujung ke ujung (hanya baris dengan ts_sync = 1)
SELECT
    device_id,
    ts_efektif,
    latensi_ujung_ms
FROM telemetri_inference
WHERE synthetic = 0
  AND di_luar_rentang = 0
  AND ts_sync = 1
  AND latensi_ujung_ms IS NOT NULL
ORDER BY latensi_ujung_ms ASC;

-- 4. Riwayat kampanye OTA termasuk kegagalan & rollback
SELECT
    h.campaign_id,
    h.device_id,
    h.fw_version_sasaran,
    h.status_akhir,
    k.state,
    k.alasan,
    k.ts_efektif
FROM kampanye_ota_header h
LEFT JOIN kampanye_ota k ON k.campaign_id = h.campaign_id
ORDER BY h.dibuat_pada DESC, k.id ASC;
