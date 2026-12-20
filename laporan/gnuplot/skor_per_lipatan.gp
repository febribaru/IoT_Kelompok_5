# Grafik skor per lipatan validasi silang (CH12)
load "gnuplot/umum.gp"
set output "../hasil/gbr/skor_per_lipatan.pdf"
set title "Skor Validasi Model per Lipatan"
set xlabel "Lipatan (Fold)"
set ylabel "Skor (F1 / Akurasi)"
set yrange [0:1.05]
set style data histograms
set style fill solid 0.8 border -1
set boxwidth 0.6

plot "../hasil/dat/skor_per_lipatan.dat" using 2:xtic(1) title "Skor" lc rgb "#2563eb"
