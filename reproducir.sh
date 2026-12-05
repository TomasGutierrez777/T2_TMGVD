#!/usr/bin/env bash
set -euo pipefail

# Uso: ./reproducir.sh /ruta/a/las/tres/trazas
# Los resultados existentes sólo se actualizan después de completar el análisis.
raiz=$(cd "$(dirname "$0")" && pwd)
entrada=$(cd "${1:-$raiz/datos}" && pwd)
salida=${SALIDA:-"$raiz/resultados"}
trabajo=$(mktemp -d "${TMPDIR:-/tmp}/cauchy-mawi.XXXXXXXX")
trap 'rm -rf -- "$trabajo"' EXIT
res="$trabajo/resultados"
base="$res/base"
mkdir -p "$base" "$trabajo/datos"
export MPLCONFIGDIR="$trabajo/matplotlib"
export OPENBLAS_NUM_THREADS=1
inicio=$SECONDS

# Se compila el conversor distribuido en Tarea 1, el sketch y la referencia exacta.
cxx=${CXX:-g++}
"$cxx" -std=c++17 -O3 "$raiz/codigo/pcap2bin.cpp" -o "$trabajo/pcap2bin"
"$cxx" -std=c++17 -O3 -march=native -ffp-contract=off "$raiz/codigo/cauchy.cpp" -lm -o "$trabajo/cauchy"
"$cxx" -std=c++17 -O3 "$raiz/codigo/exacto.cpp" -o "$trabajo/exacto"
python3 -c 'import numpy, pandas, matplotlib'

# Por defecto convierte cada .pcap.gz a IPv4 sin crear copias .pcap descomprimidas.
# Con BIN_DIR se reutilizan binarios previamente convertidos por pcap2bin.
if [[ -n "${BIN_DIR:-}" ]]; then
    bin=$(cd "$BIN_DIR" && pwd)
else
    bin="$trabajo/datos"
    for d in 25 26 30; do
        nombre="201801${d}1400"
        gzip -dc -- "$entrada/$nombre.pcap.gz" | "$trabajo/pcap2bin" > "$bin/$nombre.bin"
    done
fi

# La referencia calcula N y L por intervalo. Archiva las tablas de 60s y los
# totales por día en archivos temporales para emparejar minutos de distintas trazas.
for d in 25 26 30; do
    archivo="$bin/201801${d}1400.bin"
    for t in 10 30 60 120; do
        directorio=-
        if [[ $t == 60 ]]; then directorio="$trabajo/cuentas/$d"; fi
        "$trabajo/exacto" intervalos "$archivo" "$t" "$base/exacto_${d}_${t}.csv" "$directorio"
    done
done
for par in 25_26 26_30; do
    a=${par%_*}
    b=${par#*_}
    "$trabajo/exacto" entre "$trabajo/cuentas/$a" "$trabajo/cuentas/$b" "$base/entre_$par.csv" "$base/top_$par.csv"
done
for d in 25 26 30; do
    "$trabajo/exacto" perfil "$bin/201801${d}1400.bin" "$base/top_26_30.csv" "$base/perfil_$d.csv"
done

# Se miden las cinco semillas de 512 filas. Las otras precisiones usan prefijos
# y los intervalos mayores se forman sumando los sketches contiguos de 10s.
"$trabajo/cauchy" validar "$res/validacion.csv"
traza26="$bin/201801261400.bin"
for par in '42 43' '44 45' '46'; do
    procesos=()
    for s in $par; do
        "$trabajo/cauchy" "$traza26" 10 512 "$s" 65536 0 "$base/d26_t10_s${s}.csv" "$base/d26_t10_s${s}_med.csv" &
        procesos+=("$!")
    done
    for pid in "${procesos[@]}"; do wait "$pid"; done
done
for d in 25 30; do
    "$trabajo/cauchy" "$bin/201801${d}1400.bin" 60 512 42 65536 0 "$base/d${d}_t60_s42.csv" "$base/d${d}_t60_s42_med.csv"
done

# Prueba del caché en los mismos dos primeros intervalos de 10s.
for b in 0 4096; do
    "$trabajo/cauchy" "$traza26" 10 512 42 "$b" 2 "$base/val_cache_${b}.csv" "$base/val_cache_${b}_med.csv"
done

# Pruebas de rendimiento secuenciales para no competir entre configuraciones.
# Sólo el caso sin caché termina tras el primer minuto, como permite la pauta.
for b in 65536 4096 256 0; do
    limite=0
    if [[ $b == 0 ]]; then limite=1; fi
    "$trabajo/cauchy" "$traza26" 60 512 42 "$b" "$limite" "$base/bench_${b}.csv" "$base/bench_${b}_med.csv"
done

# El análisis verifica los conteos y genera la figura y todas las tablas del
# informe a partir de las mediciones recién terminadas.
python3 "$raiz/codigo/analisis.py" "$res"
python3 "$raiz/codigo/tablas.py" "$res" "$raiz/referencias/tarea1.csv"
mkdir -p "$salida"
cp -a "$res/." "$salida/"
printf 'Resultados en %s. Tiempo total: %s s.\n' "$salida" "$((SECONDS-inicio))"
