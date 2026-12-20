-- Query 3: Sebaran hasil inferensi (SQLite, wajib filter synthetic = 0 dan di_luar_rentang = 0)
SELECT
    device_id,
    mode,
    tugas,
    COALESCE(label, 'regresi') AS label,
    COUNT(*) AS jumlah,
    ROUND(AVG(latensi_inferensi_us) / 1000.0, 3) AS rata_latensi_inferensi_ms
FROM telemetri_inference
WHERE synthetic = 0
  AND di_luar_rentang = 0
GROUP BY device_id, mode, tugas, COALESCE(label, 'regresi')
ORDER BY device_id, mode, jumlah DESC;
