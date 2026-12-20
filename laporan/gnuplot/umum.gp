# Pengaturan umum grafik gnuplot -> PDF (CH12)
set terminal pdfcairo enhanced color font "Sans,10" size 14cm,9cm
set grid ytics lt 0 lw 0.8 lc rgb "#cccccc"
set border 3 lw 1.2
set tics nomirror
set key top right box opaque
set datafile separator "\t"
