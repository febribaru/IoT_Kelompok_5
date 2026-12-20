#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

KERJA="$(mktemp -d)"
trap 'rm -rf "$KERJA"' EXIT

echo "[1/4] Jalankan query SQL (SQLite)..."
# sqlite3 -header -csv ../cloud/database/iot5_platform.db < query/01_kesehatan_penerimaan.sql > ../hasil/dat/penerimaan.csv

echo "[2/4] Bangkitkan nilai.tex dari hasil/stat.json..."
python3 tools/bangkit_nilai.py

echo "[3/4] Bangkitkan grafik gnuplot..."
# gnuplot gnuplot/latensi_cdf.gp

echo "[4/4] Kompilasi laporan LaTeX ke PDF (T-SEC-03)..."
if [ -f "laporan.tex" ]; then
  timeout 120 pdflatex -no-shell-escape -interaction=nonstopmode -output-directory "$KERJA" laporan.tex
  if [ -f "referensi.bib" ]; then
    cp referensi.bib "$KERJA/"
    (cd "$KERJA" && bibtex laporan) || true
  fi
  timeout 120 pdflatex -no-shell-escape -interaction=nonstopmode -output-directory "$KERJA" laporan.tex
  timeout 120 pdflatex -no-shell-escape -interaction=nonstopmode -output-directory "$KERJA" laporan.tex
  cp "$KERJA/laporan.pdf" ../hasil/laporan.pdf
  echo "Selesai: ../hasil/laporan.pdf"
else
  echo "laporan.tex belum disalin ke folder laporan/"
fi