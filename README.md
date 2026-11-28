# Tarea 2. Cambio del tráfico con un sketch de Cauchy

Martín Fuentealba y Tomás Gutiérrez. Tópicos en Grandes Volúmenes de Datos, 2026.

Repositorio del grupo [T2_TMGVD](https://github.com/TomasGutierrez777/T2_TMGVD).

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
