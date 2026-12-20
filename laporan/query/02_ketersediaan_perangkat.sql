-- Query 2: Ketersediaan perangkat (SQLite, wajib filter synthetic = 0)
SELECT
    device_id,
    SUM(CASE WHEN status = 'online' THEN 1 ELSE 0 END) AS jumlah_online,
    SUM(CASE WHEN status = 'offline' THEN 1 ELSE 0 END) AS jumlah_offline,
    MIN(ts_efektif) AS pertama_terlihat,
    MAX(ts_efektif) AS terakhir_terlihat
FROM kejadian_state_online
WHERE synthetic = 0
GROUP BY device_id
ORDER BY device_id;
