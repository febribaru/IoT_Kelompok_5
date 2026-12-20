# Grafik linimasa kampanye OTA (CH12)
load "gnuplot/umum.gp"
set output "../hasil/gbr/ota_timeline.pdf"
set title "Progres Chunk Kampanye OTA"
set xlabel "Waktu Efektif"
set ylabel "Chunk Diterima"
set xdata time
set timefmt "%Y-%m-%dT%H:%M:%S"
set format x "%H:%M"
set xtics rotate by -30

plot "../hasil/dat/ota_timeline.dat" using 10:7 with linespoints pt 7 ps 0.8 lw 1.8 lc rgb "#dc2626" title "Chunk Diterima"
