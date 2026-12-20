-- Query 6: Pembandingan antarperangkat (SQLite, wajib filter synthetic = 0 dan di_luar_rentang = 0)
SELECT
    i.device_id,
    i.fw_version,
    i.mode,
    COUNT(*) AS total_inferensi,
    ROUND(AVG(i.latensi_inferensi_us) / 1000.0, 3) AS rata_latensi_inferensi_ms,
    ROUND(AVG(i.latensi_ujung_ms), 3) AS rata_latensi_ujung_ms,
    ROUND(MIN(i.latensi_ujung_ms), 3) AS min_latensi_ujung_ms,
    ROUND(MAX(i.latensi_ujung_ms), 3) AS max_latensi_ujung_ms
FROM telemetri_inference i
WHERE i.synthetic = 0
  AND i.di_luar_rentang = 0
GROUP BY i.device_id, i.fw_version, i.mode
ORDER BY i.device_id, i.mode;
