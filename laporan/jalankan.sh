#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "[1/4] Jalankan query SQL (butuh konfigurasi DB Boy)..."
# psql "$DATABASE_URL" -f query/01_kesehatan_penerimaan.sql --csv > ../hasil/dat/penerimaan.csv

echo "[2/4] Bangkitkan nilai.tex dari hasil/stat.json..."
python3 tools/bangkit_nilai.py

echo "[3/4] Bangkitkan grafik gnuplot..."
# gnuplot gnuplot/latensi_cdf.gp

echo "[4/4] Kompilasi laporan LaTeX ke PDF..."
if [ -f "laporan.tex" ]; then
  pdflatex -no-shell-escape -interaction=nonstopmode laporan.tex
  bibtex laporan || true
  pdflatex -no-shell-escape -interaction=nonstopmode laporan.tex
  pdflatex -no-shell-escape -interaction=nonstopmode laporan.tex
else
  echo "laporan.tex belum disalin ke folder laporan/"
fi