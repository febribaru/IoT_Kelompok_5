-- Query 1: Kesehatan penerimaan (wajib filter synthetic = false)
SELECT
    device_id,
    DATE_TRUNC('hour', received_at) AS jam,
    COUNT(*) FILTER (WHERE status = 'accepted') AS diterima,
    COUNT(*) FILTER (WHERE status = 'rejected') AS ditolak,
    COUNT(*) FILTER (WHERE status = 'duplicate') AS duplikat
FROM telemetry_ingest_log
WHERE synthetic = false
GROUP BY device_id, DATE_TRUNC('hour', received_at)
ORDER BY jam, device_id;