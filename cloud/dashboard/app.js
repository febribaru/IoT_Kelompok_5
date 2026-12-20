const esc = (v) => String(v ?? '')
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;');

let otaFilesCache = [];

function fmtSec(s) {
  const n = Number(s || 0);
  if (n < 60) return `${n} dtk`;
  if (n < 3600) return `${Math.floor(n / 60)}m ${n % 60}d`;
  return `${Math.floor(n / 3600)}j ${Math.floor((n % 3600) / 60)}m`;
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  const chunk = 0x8000;
  let binary = '';
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

function guessVersionFromFilename(name) {
  const m = name.match(/v?(\d+\.\d+\.\d+(?:-failtest)?)/i);
  if (!m) return null;
  const ver = m[1];
  const parts = ver.split('-')[0].split('.').map(Number);
  const code = (parts[0] || 0) * 1000 + (parts[1] || 0) * 100 + (parts[2] || 0);
  return { ver, code: code > 0 ? code : 101 };
}

async function loadOtaFiles(selectRelPath = '') {
  const res = await fetch('/api/ota/files');
  const data = await res.json();
  otaFilesCache = data.files || [];
  const sel = document.getElementById('depBinSelect');
  const prev = selectRelPath || sel.value;
  sel.innerHTML = otaFilesCache.map((f) => {
    const tag = f.isolated_failtest ? '[FAILTEST-I4] ' : '';
    return `<option value="${esc(f.rel_path)}">${tag}${esc(f.filename)} (${f.size_byte} B | sha256:${esc(f.sha256.slice(0, 10))}...)</option>`;
  }).join('') || '<option value="">-- Belum ada file .bin --</option>';

  if (prev && otaFilesCache.some((f) => f.rel_path === prev)) {
    sel.value = prev;
  } else {
    const v101 = otaFilesCache.find((f) => f.filename.includes('0.1.1'));
    if (v101) sel.value = v101.rel_path;
  }
  syncDeployFieldsFromSelectedBin();
}

function syncDeployFieldsFromSelectedBin() {
  const selVal = document.getElementById('depBinSelect').value;
  const item = otaFilesCache.find((f) => f.rel_path === selVal);
  if (!item) return;
  const guessed = guessVersionFromFilename(item.filename);
  if (guessed) {
    document.getElementById('depFwVersion').value = guessed.ver;
    document.getElementById('depFwCode').value = guessed.code;
  }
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

  document.getElementById('registriBody').innerHTML = (data.d4_registri || []).map((r) => `
    <tr>
      <td><code>${esc(r.fw_version)}</code></td>
      <td>${esc(r.fw_version_code)}</td>
      <td>${esc(r.fw_size_byte)}</td>
      <td><code>${esc(String(r.fw_sha256 || '').slice(0, 16))}...</code></td>
      <td>${esc(r.tanggal_unggah)}</td>
      <td>${esc(r.catatan_perubahan || '-')}</td>
    </tr>
  `).join('') || '<tr><td colspan="6">Registri masih kosong.</td></tr>';

  const disp = data.ota_dispatch || {};
  if (disp.phase && disp.phase !== 'IDLE') {
    const errPart = disp.error ? ` | Galat: ${esc(disp.error)}` : '';
    document.getElementById('deployStatusBox').innerHTML =
      `Kampanye <code>${esc(disp.campaign_id || '-')}</code> &rarr; <code>${esc(disp.device_id || '-')}</code>: ` +
      `<strong>${esc(disp.phase)}</strong> (${esc(disp.chunks_sent)}/${esc(disp.chunks_total)} chunk, ` +
      `auto_reboot=${disp.auto_reboot ? 'YA' : 'TIDAK'})${errPart}`;
  }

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

document.getElementById('otaBinFile').addEventListener('change', (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  const g = guessVersionFromFilename(f.name);
  if (g) {
    document.getElementById('upFwVersion').value = g.ver;
    document.getElementById('upFwCode').value = g.code;
  }
  if (f.name.toLowerCase().includes('failtest')) {
    document.getElementById('upIsolatedFailtest').checked = true;
  }
});

document.getElementById('depBinSelect').addEventListener('change', syncDeployFieldsFromSelectedBin);

document.getElementById('otaUploadForm').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const box = document.getElementById('uploadStatusBox');
  const fileInput = document.getElementById('otaBinFile');
  const file = fileInput.files[0];
  if (!file) return;

  box.textContent = `Membaca & mengunggah ${file.name} (${file.size} byte)...`;
  try {
    const buf = await file.arrayBuffer();
    const payload = {
      filename: file.name,
      data_base64: arrayBufferToBase64(buf),
      fw_version: document.getElementById('upFwVersion').value.trim(),
      fw_version_code: Number(document.getElementById('upFwCode').value),
      catatan: document.getElementById('upCatatan').value.trim(),
      isolated_failtest: document.getElementById('upIsolatedFailtest').checked,
    };
    const res = await fetch('/api/ota/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      box.innerHTML = `<span class="badge kritis">GAGAL</span> ${esc(out.error || 'Upload ditolak')}`;
      return;
    }
    box.innerHTML =
      `<span class="badge daring">TERUNGGAH</span> <code>${esc(out.filename)}</code> ` +
      `(${out.fw_size_byte} B) | SHA-256: <code>${esc(out.fw_sha256.slice(0, 16))}...</code>`;
    await loadOtaFiles(out.rel_path);
    await refreshDashboard();
  } catch (err) {
    box.innerHTML = `<span class="badge kritis">GALAT</span> ${esc(err.message)}`;
  }
});

document.getElementById('otaDeployForm').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const box = document.getElementById('deployStatusBox');
  const relPath = document.getElementById('depBinSelect').value;
  const item = otaFilesCache.find((f) => f.rel_path === relPath);
  const payload = {
    rel_path: relPath,
    tenant: document.getElementById('depTenant').value.trim(),
    device_id: document.getElementById('depDeviceId').value.trim(),
    campaign_id: document.getElementById('depCampaignId').value.trim(),
    fw_version: document.getElementById('depFwVersion').value.trim(),
    fw_version_code: Number(document.getElementById('depFwCode').value),
    rate: Number(document.getElementById('depRate').value),
    auto_reboot: document.getElementById('depAutoReboot').checked,
    corrupt_hash: document.getElementById('depCorruptHash').checked,
    duplicate_chunk: document.getElementById('depDupChunk').checked,
    isolated_failtest: item ? Boolean(item.isolated_failtest) : false,
  };
  box.textContent = 'Mengirim manifes ota/offer & potongan Base64 via MQTT...';
  try {
    const res = await fetch('/api/ota/deploy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      box.innerHTML = `<span class="badge kritis">GAGAL</span> ${esc(out.error || 'Deploy gagal')}`;
      return;
    }
    box.innerHTML =
      `<span class="badge daring">DIKIRIM</span> Kampanye <code>${esc(out.campaign_id)}</code> &rarr; ` +
      `<code>${esc(out.device_id)}</code> via <code>${esc(out.broker)}</code> (auto_reboot=${out.auto_reboot ? 'YA' : 'TIDAK'})`;
    setTimeout(refreshDashboard, 600);
  } catch (err) {
    box.innerHTML = `<span class="badge kritis">GALAT</span> ${esc(err.message)}`;
  }
});

document.getElementById('refreshBtn').addEventListener('click', () => {
  loadOtaFiles();
  refreshDashboard();
});
document.getElementById('windowSelect').addEventListener('change', refreshDashboard);
loadOtaFiles();
refreshDashboard();
setInterval(refreshDashboard, 3000);
