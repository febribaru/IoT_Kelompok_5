-- Query 1: Kesehatan penerimaan (SQLite, wajib filter synthetic = 0)
SELECT
    device_id,
    strftime('%Y-%m-%d %H:00:00', ts_terima) AS jam,
    SUM(CASE WHEN status = 'diterima' THEN 1 ELSE 0 END) AS diterima,
    SUM(CASE WHEN status = 'ditolak' THEN 1 ELSE 0 END) AS ditolak,
    SUM(CASE WHEN status = 'duplikat' THEN 1 ELSE 0 END) AS duplikat
FROM audit_penerimaan
WHERE synthetic = 0
GROUP BY device_id, strftime('%Y-%m-%d %H:00:00', ts_terima)
ORDER BY jam, device_id;