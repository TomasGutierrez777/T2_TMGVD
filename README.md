# Tarea 2. Cambio del tráfico con un sketch de Cauchy

## Reproducir desde las tres capturas

Desde la carpeta que contiene este README, ejecutar en Linux:

```bash
./reproducir.sh /ruta/a/las/tres/trazas
```

El argumento es el directorio de los tres archivos `.pcap.gz`. Si se omite, el script busca una carpeta `datos/` junto a este README. En la disposición local de la tarea, las capturas están en la carpeta superior a `T2_TMGVD/`. Desde la raíz del repositorio se ejecuta el siguiente comando.

```bash
./reproducir.sh ..
```

El script compila el conversor y los dos programas de C++, convierte las tres capturas a registros IPv4, ejecuta los experimentos y genera la figura y todas las tablas del informe en `resultados/`. Los binarios de paquetes y las tablas grandes por minuto se crean en un directorio temporal. Las capturas se conservan por separado del material de entrega. Si ya se convirtieron con el `pcap2bin` suministrado, se pueden reutilizar:

```bash
BIN_DIR=../datos ./reproducir.sh ..
```

En ese caso, `BIN_DIR` debe contener los tres archivos con los mismos nombres de fecha y extensión `.bin`. La variable opcional `SALIDA` permite elegir el directorio de resultados.

### Entorno de ejecución

Se usó Linux Mint 22.3 x86-64, procesador Intel Core i7-1355U, GNU Bash 5.2.21, gzip 1.12, g++ 13.3.0 con C++17, glibc 2.39, Python 3.12.3, NumPy 1.26.4, pandas 2.1.4 y Matplotlib 3.6.3. La ruta vectorial de la tangente usa AVX2 y glibc 2.35 o posterior. La ruta escalar conserva el mismo algoritmo en los demás equipos Linux little-endian.

El procesamiento desde los archivos comprimidos toma unos **10 minutos** en el equipo de prueba. En la verificación coincidieron los conteos, las 2.025 estimaciones entre intervalos y el número de llamadas. Las mediciones de paquetes por segundo varían con el hardware y la carga del sistema. Las tres conversiones suman 7,18GB decimales. Reservar alrededor de 10GB temporales adicionales a las capturas comprimidas durante la ejecución.

### Trazas y parámetros

MAWI Working Group Traffic Archive, punto F, capturas de las 14:00 de enero de 2018:

| Fecha | Captura original | Uso |
|---|---|---|
| 25 de enero | [201801251400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801251400.pcap.gz) | Comparación 25 y 26 |
| 26 de enero | [201801261400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801261400.pcap.gz) | Intervalos consecutivos y ambos pares de días |
| 30 de enero | [201801301400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801301400.pcap.gz) | Contraste 26 y 30 |

La clave es la IP de destino. Cada paquete IPv4 aporta una unidad. Los intervalos son de 10, 30, 60 y 120 segundos, con 32, 128 y 512 filas y semillas 42, 43, 44, 45 y 46. El experimento principal usa una caché de 65.536 pares. Las mediciones de caché usan B = 0, 256, 4.096 y 65.536. Entre días se usan 512 filas y semilla 42. El control de semillas distintas usa 43 en el día 26 y 42 en el otro día. Los prefijos del sketch de 512 filas y las sumas de intervalos contiguos permiten reutilizar los cálculos.

El último intervalo queda abierto para la comparación entre minutos. Para obtener el total de la captura se vacía también ese intervalo y se suma su sketch. La FAQ de MAWI indica que la correspondencia entre una IP real y su etiqueta pública se mantiene dentro de una captura diaria. Las comparaciones entre días se interpretan sobre estas etiquetas. [FAQ de MAWI, pregunta 9](https://mawi.wide.ad.jp/mawi/faq.html)

## Código y ejecución individual

| Archivo | Función |
|---|---|
| `reproducir.sh` | Ejecuta la conversión, la referencia, el sketch y las mediciones. Genera la figura y las tablas. |
| `codigo/pcap2bin.cpp` | Conversor distribuido en Tarea 1. Produce registros de 24 bytes y descarta IPv6 por defecto. |
| `codigo/traza.hpp` | Lee registros por bloques y aplica los bordes temporales comunes a ambos métodos. |
| `codigo/cauchy.cpp` y `codigo/tangentes.hpp` | Pesos, proyección, caché configurable, comparación, validaciones y medición de tiempo. |
| `codigo/exacto.cpp` | Cuenta las IP por intervalo, compara días y caracteriza las principales direcciones de destino por protocolo y puertos. |
| `codigo/analisis.py` | Verifica conteos y equivalencias, calcula errores, genera los CSV y dibuja la figura de cuatro paneles. |
| `codigo/tablas.py` | Convierte los resultados medidos en las tablas y valores numéricos del informe. |
| `referencias/tarea1.csv` | Medianas de error de CMS y CountSketch usadas en la comparación con la Tarea 1. |

Para correr el sketch en una sola configuración, con un archivo ya convertido:

```bash
g++ -std=c++17 -O3 -march=native -ffp-contract=off codigo/cauchy.cpp -lm -o cauchy
./cauchy /ruta/201801261400.bin 60 512 42 4096 0 sketch.csv medicion.csv
```

Los argumentos después del binario de datos son segundos de cada ventana, número de filas, semilla, pares en caché, máximo de intervalos, archivo de sketches y archivo de medición. El límite 0 procesa la traza completa. Una caché de tamaño 0 actualiza por paquete. Los modos de la referencia exacta son `intervalos`, `entre` y `perfil`. Sus invocaciones completas están en `reproducir.sh`.

## Resultados

| Salida | Contenido |
|---|---|
| `resultados/resumen.csv`, `intervalos.csv`, `intervalos.pdf` | Error por T y k, valores por par y semilla, y figura del cambio normalizado. |
| `resultados/duraciones.csv`, `rendimiento.csv`, `validaciones.csv` | Duraciones y comparaciones, memoria, tiempos, fracción de llamadas y controles del sketch. |
| `resultados/entre_dias.csv`, `mayores_cambios.csv`, `perfiles_ip.csv`, `protocolos.csv` | Resultados exactos y aproximados por minuto y en total, IP de mayor contribución y composición del tráfico. |
| `resultados/base/` | Salidas originales de los programas. Conserva las filas de los sketches, referencias exactas y mediciones de tiempo. |
| `resultados/tabla_*.tex`, `valores.tex` | Ocho tablas en LaTeX y valores numéricos citados en el informe. |

Para regenerar la figura y las tablas usando las mediciones incluidas, ejecutar desde la raíz del repositorio.

```bash
python3 codigo/analisis.py resultados
python3 codigo/tablas.py resultados referencias/tarea1.csv
```
