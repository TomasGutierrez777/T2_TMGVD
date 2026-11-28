#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>

// En Linux con AVX2, libmvec ofrece la misma tangente de doble precisión por grupos de 4.
// En los demás equipos el sketch usa la ruta escalar de la biblioteca estándar.
#if defined(__AVX2__) && defined(__GLIBC__) && defined(__GLIBC_PREREQ)
#if __GLIBC_PREREQ(2,35)
#define MAWI_TAN_VECTORIAL
using Enteros4 = uint64_t __attribute__((vector_size(32)));
using Reales4 = double __attribute__((vector_size(32)));
extern "C" Reales4 _ZGVdN4v_tan(Reales4);

inline void sumar_cuatro(const uint64_t* filas, double* y, uint32_t ip, uint32_t cantidad) {
    Enteros4 z;
    std::memcpy(&z,filas,sizeof z);
    z = (z ^ static_cast<uint64_t>(ip)) + 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    z ^= z >> 31;
    // Los 52 bits como mantisa representan 1 + m / 2^52 exactamente.
    z = (z >> 12) | 0x3ff0000000000000ULL;
    Reales4 u, acumuladas;
    std::memcpy(&u,&z,sizeof u);
    const auto pesos = _ZGVdN4v_tan(((u - 1.5) + 0x1p-53) * 3.14159265358979323846);
    std::memcpy(&acumuladas,y,sizeof acumuladas);
    acumuladas += pesos * static_cast<double>(cantidad);
    std::memcpy(y,&acumuladas,sizeof acumuladas);
}
#endif
#endif
