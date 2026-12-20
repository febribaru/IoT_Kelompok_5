-- Query 5: Kampanye OTA (SQLite, wajib filter synthetic = 0)
SELECT
    k.campaign_id,
    k.device_id,
    k.state,
    k.state_sebelumnya,
    k.fw_version_berjalan,
    k.fw_version_sasaran,
    k.chunk_diterima,
    k.chunk_total,
    k.alasan,
    k.ts_efektif
FROM kampanye_ota k
WHERE k.synthetic = 0
ORDER BY k.campaign_id, k.device_id, k.ts_efektif ASC;
