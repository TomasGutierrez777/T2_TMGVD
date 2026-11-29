# Tarea 2. Cambio del tráfico con un sketch de Cauchy

## Trazas MAWI

El cambio de tráfico se mide con la cantidad de paquetes IPv4 que recibe cada IP de destino. Las tres capturas se tomaron en el punto F a las 14:00 de enero de 2018.

| Fecha | Captura original | Uso |
|---|---|---|
| 25 de enero | [201801251400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801251400.pcap.gz) | Comparación 25 y 26 |
| 26 de enero | [201801261400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801261400.pcap.gz) | Intervalos consecutivos y ambos pares de días |
| 30 de enero | [201801301400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801301400.pcap.gz) | Contraste 26 y 30 |

## Conversión y lectura

El conversor de la Tarea 1 produce un registro de 24 bytes por paquete IPv4. El lector en C++17 usa el primer paquete como origen de los intervalos e incluye el borde derecho de cada intervalo.

Desde la raíz del repositorio, con la captura comprimida en la carpeta superior, se puede convertir el día 26 así.

```bash
g++ -std=c++17 -O3 codigo/pcap2bin.cpp -o /tmp/pcap2bin
gzip -dc ../201801261400.pcap.gz | /tmp/pcap2bin > /tmp/201801261400.bin
```

## Conteo exacto por destino

La referencia cuenta los paquetes por IP en una tabla hash. Con dos intervalos consecutivos calcula la suma de las diferencias absolutas por destino. El modo `entre` compara dos capturas y el modo `perfil` cuenta protocolos y puertos de los destinos con mayores cambios. Las mediciones de referencia se encuentran en `resultados/base/`.

```bash
g++ -std=c++17 -O3 codigo/exacto.cpp -o /tmp/exacto
/tmp/exacto intervalos /tmp/201801261400.bin 60 /tmp/exacto_26_60.csv -
```

El argumento final `-` conserva únicamente los resultados numéricos. Si se indica un directorio, se guardan allí las tablas de cada intervalo cerrado y el total diario para comparar dos días.

## Sketch de Cauchy y caché

La semilla fija los pesos de cada destino en cada fila. La caché agrupa paquetes de la misma IP antes de actualizar el vector. La distancia estimada entre intervalos es la mediana de las diferencias absolutas entre sus filas.

```bash
g++ -std=c++17 -O3 -march=native -ffp-contract=off codigo/cauchy.cpp -lm -o /tmp/cauchy
/tmp/cauchy validar /tmp/validacion.csv
/tmp/cauchy /tmp/201801261400.bin 60 512 42 4096 0 /tmp/sketch.csv /tmp/medicion.csv
```

El ejemplo usa ventanas de 60 segundos, 512 filas, semilla 42 y 4.096 pares en la caché. El último cero indica que se procesa la captura completa. Los controles de pesos y de caché están en `resultados/validacion.csv` y en los archivos `val_cache_*` de `resultados/base/`.

## Análisis de los experimentos

Con Python 3, NumPy, pandas y Matplotlib, se pueden regenerar los resúmenes y la figura a partir de las salidas de los programas incluidas en `resultados/base/`.

```bash
python3 codigo/analisis.py resultados
```

El análisis compara los intervalos consecutivos del día 26 con cinco semillas y cuatro duraciones. También compara los días 25 y 26 y los días 26 y 30, identifica los destinos que más aportan al cambio y mide el efecto del tamaño de la caché.

## Ejecutar todos los experimentos

Con las tres capturas MAWI en la carpeta superior al repositorio, ejecutar desde la raíz del proyecto.

```bash
./reproducir.sh ..
```

El script compila los programas, convierte las capturas y deja las mediciones, la figura y las tablas del informe en `resultados/`. El archivo `referencias/tarea1.csv` contiene los valores de CMS y CountSketch usados para la comparación con la Tarea 1.
