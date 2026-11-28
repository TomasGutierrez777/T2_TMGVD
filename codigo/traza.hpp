#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <stdexcept>
#include <string>
#include <vector>

struct Paquete {
    uint64_t tiempo;
    uint32_t origen, destino;
    uint16_t puerto_origen, puerto_destino, largo;
    uint8_t protocolo, flags;
};
static_assert(sizeof(Paquete) == 24, "Se requiere el formato de pcap2bin");

struct Resumen {
    uint64_t primero = 0, ultimo = 0, paquetes = 0, intervalo = 1;
};

// El primer paquete fija el origen. Un paquete en el borde pertenece al intervalo que termina.
template<class Registrar, class Cerrar>
Resumen recorrer(const std::string& ruta, unsigned segundos, unsigned limite,
                 Registrar registrar, Cerrar cerrar) {
    if (!segundos) throw std::invalid_argument("T debe ser positivo");
    std::ifstream datos(ruta, std::ios::binary);
    if (!datos) throw std::runtime_error("No se puede abrir " + ruta);
    std::vector<Paquete> bloque(32768);
    Resumen r;
    const uint64_t ancho = uint64_t(segundos) * 1000000;
    uint64_t borde = 0;
    while (datos) {
        datos.read(reinterpret_cast<char*>(bloque.data()), bloque.size() * sizeof(Paquete));
        const auto bytes = datos.gcount();
        if (bytes % sizeof(Paquete)) throw std::runtime_error("Registro incompleto");
        for (size_t n = 0; n < size_t(bytes)/sizeof(Paquete); ++n) {
            const auto& p = bloque[n];
            if (!r.paquetes) { r.primero = p.tiempo; borde = r.primero + ancho; }
            if (p.tiempo < r.ultimo) throw std::runtime_error("Traza fuera de orden");
            while (p.tiempo > borde) {
                cerrar(r.intervalo, true);
                if (limite && r.intervalo == limite) return r;
                ++r.intervalo;
                borde += ancho;
            }
            registrar(p);
            ++r.paquetes;
            r.ultimo = p.tiempo;
        }
    }
    if (datos.bad() || !r.paquetes) throw std::runtime_error("Traza vacía o ilegible");
    cerrar(r.intervalo, false); // Se conserva para el total del día, no para comparaciones consecutivas.
    return r;
}

inline std::ofstream salida(const std::string& ruta, bool binaria = false) {
    std::ofstream f(ruta, binaria ? std::ios::binary : std::ios::out);
    f.exceptions(std::ios::badbit | std::ios::failbit);
    f << std::setprecision(17);
    return f;
}
