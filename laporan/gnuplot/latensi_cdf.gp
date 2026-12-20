# Grafik CDF latensi ujung ke ujung (CH12)
load "gnuplot/umum.gp"
set output "../hasil/gbr/latensi_cdf.pdf"
set title "CDF Latensi Ujung ke Ujung (Data Nyata I2-I4)"
set xlabel "Latensi Ujung ke Ujung (ms)"
set ylabel "Probabilitas Kumulatif"
set yrange [0:1.05]

plot "../hasil/dat/latensi_cdf.dat" using 6:(1.0) smooth cumulative title "Latensi (ms)" lw 2 lc rgb "#16a34a"
