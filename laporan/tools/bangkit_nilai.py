import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAT_PATH = ROOT / "hasil" / "stat.json"
OUT_PATH = ROOT / "laporan" / "nilai.tex"

LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
}
ESCAPE_RE = re.compile(r"[\\&%$#_{}]")

def escape_latex(val) -> str:
    return ESCAPE_RE.sub(lambda m: LATEX_ESCAPES[m.group(0)], str(val))

def main():
    if not STAT_PATH.exists():
        print(f"File belum ada: {STAT_PATH}")
        return

    with STAT_PATH.open("r", encoding="utf-8") as f:
        s = json.load(f)

    def cmd(nama: str, key: str, default) -> str:
        return f"\\newcommand{{\\{nama}}}{{{escape_latex(s.get(key, default))}}}"

    lines = [
        cmd("periodeAwal", "periode_awal", "TBA"),
        cmd("periodeAkhir", "periode_akhir", "TBA"),
        cmd("waktuBangkit", "waktu_bangkit", "TBA"),
        cmd("versiPembangkit", "versi_pembangkit", "1.0.0"),
        cmd("jumlahPerangkat", "jumlah_perangkat", 0),
        cmd("barisDipakai", "baris_dipakai", 0),
        cmd("barisDikecualikan", "baris_dikecualikan", 0),
        cmd("hashStat", "sha256_stat", "TBA"),
        cmd("pesanDiterima", "pesan_diterima", 0),
        cmd("pesanDitolak", "pesan_ditolak", 0),
        cmd("pesanDuplikat", "pesan_duplikat", 0),
        cmd("lajuPenolakan", "laju_penolakan", 0.0),
        cmd("latensiMedian", "latensi_median_ms", 0.0),
        cmd("latensiPsembilanlima", "latensi_p95_ms", 0.0),
        cmd("kampanyeOtaBerhasil", "ota_berhasil", 0),
        cmd("kampanyeOtaRollback", "ota_rollback", 0),
    ]

    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Berhasil membangkitkan: {OUT_PATH}")

if __name__ == "__main__":
    main()