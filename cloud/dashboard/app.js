const esc = (v) => String(v ?? '')
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;');

function fmtSec(s) {
  const n = Number(s || 0);
  if (n < 60) return `${n} dtk`;
  if (n < 3600) return `${Math.floor(n / 60)}m ${n % 60}d`;
  return `${Math.floor(n / 3600)}j ${Math.floor((n % 3600) / 60)}m`;
}

async function refreshDashboard() {
  const win = document.getElementById('windowSelect').value;
  const res = await fetch(`/api/dashboard?window=${encodeURIComponent(win)}`);
  const data = await res.json();

  document.getElementById('devicesBody').innerHTML = (data.d1_d2_devices || []).map((d) => `
    <tr>
      <td><code>${esc(d.device_id)}</code></td>
      <td><span class="badge ${esc(d.status_code)}">${esc(d.status_label)}</span></td>
      <td>${esc(d.alasan_status)}</td>
      <td><code>${esc(d.fw_version_telemetri)}</code></td>
      <td>${esc(d.slot_aktif)}</td>
      <td>${esc(d.mode)}</td>
      <td>${d.sec_ago !== null ? fmtSec(d.sec_ago) + ' lalu' : '-'}</td>
    </tr>
  `).join('') || '<tr><td colspan="7">Belum ada perangkat terdaftar.</td></tr>';

  const ing = data.d5_ingestion || {};
  document.getElementById('kpiDiterima').textContent = ing.diterima ?? 0;
  document.getElementById('kpiDitolak').textContent = ing.ditolak ?? 0;
  document.getElementById('kpiDuplikat').textContent = ing.duplikat ?? 0;
  document.getElementById('kpiLaju').textContent = `${ing.laju_penolakan_persen ?? 0}%`;

  document.getElementById('deadLetterBody').innerHTML = (ing.surat_mati_terbaru || []).map((r) => `
    <tr>
      <td>${esc(r.ts_terima)}</td>
      <td><code>${esc(r.topik_asal)}</code></td>
      <td><code>${esc(r.alasan_tolak)}</code></td>
      <td>${esc(r.ukuran_byte)}</td>
    </tr>
  `).join('') || '<tr><td colspan="4">Tidak ada surat mati.</td></tr>';

  document.getElementById('alarmsBody').innerHTML = (data.d6_alarms || []).map((a) => `
    <tr>
      <td>${esc(a.ts_efektif)}</td>
      <td><code>${esc(a.device_id)}</code></td>
      <td><span class="badge ${esc(a.tingkat)}">${esc(a.tingkat)}</span></td>
      <td>${esc(a.jenis)}</td>
      <td>${esc(a.pesan_bersih)}</td>
    </tr>
  `).join('') || '<tr><td colspan="5">Tidak ada alarm tercatat.</td></tr>';

  document.getElementById('otaBody').innerHTML = (data.d4_ota_campaigns || []).map((o) => `
    <tr>
      <td><code>${esc(o.campaign_id)}</code></td>
      <td><code>${esc(o.device_id)}</code></td>
      <td><code>${esc(o.state)}</code></td>
      <td>${esc(o.chunk_diterima)} / ${esc(o.chunk_total)}</td>
      <td>${fmtSec(o.lama_di_keadaan_s)}</td>
      <td><code>${esc(o.fw_version_berjalan)}</code> &rarr; <code>${esc(o.fw_version_sasaran || '-')}</code></td>
      <td>${o.mandek ? '<span class="badge kritis">MANDEK</span>' : '<span class="badge daring">Normal</span>'}</td>
    </tr>
  `).join('') || '<tr><td colspan="7">Belum ada kampanye OTA.</td></tr>';

  document.getElementById('tsBody').innerHTML = (data.d3_timeseries || []).map((t) => `
    <tr>
      <td>${esc(t.ts_efektif)}</td>
      <td><code>${esc(t.device_id)}</code></td>
      <td>${esc(t.mode)}</td>
      <td>${t.synthetic ? 'YA' : 'TIDAK'}</td>
      <td>${esc(t.tugas)}</td>
      <td>${esc(t.label || t.nilai_json || '-')}</td>
      <td>${esc(t.latensi_inferensi_us)}</td>
      <td>${t.latensi_ujung_ms !== null ? Number(t.latensi_ujung_ms).toFixed(2) : 'N/A (ts_sync=false)'}</td>
    </tr>
  `).join('') || '<tr><td colspan="8">Belum ada data inferensi pada rentang ini.</td></tr>';
}

document.getElementById('refreshBtn').addEventListener('click', refreshDashboard);
document.getElementById('windowSelect').addEventListener('change', refreshDashboard);
refreshDashboard();
setInterval(refreshDashboard, 5000);
