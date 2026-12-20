import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAT_PATH = ROOT / "hasil" / "stat.json"
OUT_PATH = ROOT / "laporan" / "nilai.tex"

def main():
    if not STAT_PATH.exists():
        print(f"File belum ada: {STAT_PATH}")
        return

    with STAT_PATH.open("r", encoding="utf-8") as f:
        s = json.load(f)

    lines = [
        f"\\newcommand{{\\periodeAwal}}{{{s.get('periode_awal', 'TBA')}}}",
        f"\\newcommand{{\\periodeAkhir}}{{{s.get('periode_akhir', 'TBA')}}}",
        f"\\newcommand{{\\waktuBangkit}}{{{s.get('waktu_bangkit', 'TBA')}}}",
        f"\\newcommand{{\\versiPembangkit}}{{{s.get('versi_pembangkit', '1.0.0')}}}",
        f"\\newcommand{{\\jumlahPerangkat}}{{{s.get('jumlah_perangkat', 0)}}}",
        f"\\newcommand{{\\barisDipakai}}{{{s.get('baris_dipakai', 0)}}}",
        f"\\newcommand{{\\barisDikecualikan}}{{{s.get('baris_dikecualikan', 0)}}}",
        f"\\newcommand{{\\hashStat}}{{{s.get('sha256_stat', 'TBA')}}}",
        f"\\newcommand{{\\pesanDiterima}}{{{s.get('pesan_diterima', 0)}}}",
        f"\\newcommand{{\\pesanDitolak}}{{{s.get('pesan_ditolak', 0)}}}",
        f"\\newcommand{{\\pesanDuplikat}}{{{s.get('pesan_duplikat', 0)}}}",
        f"\\newcommand{{\\lajuPenolakan}}{{{s.get('laju_penolakan', 0.0)}}}",
        f"\\newcommand{{\\latensiMedian}}{{{s.get('latensi_median_ms', 0.0)}}}",
        f"\\newcommand{{\\latensiPsembilanlima}}{{{s.get('latensi_p95_ms', 0.0)}}}",
        f"\\newcommand{{\\kampanyeOtaBerhasil}}{{{s.get('ota_berhasil', 0)}}}",
        f"\\newcommand{{\\kampanyeOtaRollback}}{{{s.get('ota_rollback', 0)}}}",
    ]

    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Berhasil membangkitkan: {OUT_PATH}")

if __name__ == "__main__":
    main()