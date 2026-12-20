-- Query 4: Kelatenan ujung ke ujung (SQLite, wajib filter synthetic = 0 dan di_luar_rentang = 0)
SELECT
    device_id,
    mode,
    ts_efektif,
    latensi_inferensi_us,
    ROUND(latensi_inferensi_us / 1000.0, 3) AS latensi_inferensi_ms,
    latensi_ujung_ms
FROM telemetri_inference
WHERE synthetic = 0
  AND di_luar_rentang = 0
  AND latensi_ujung_ms IS NOT NULL
ORDER BY latensi_ujung_ms ASC;
