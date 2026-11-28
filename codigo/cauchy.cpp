#include "traza.hpp"
#include "tangentes.hpp"
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>

constexpr double pi = 3.14159265358979323846;

inline uint64_t mezclar(uint64_t z) {
    z += 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

inline double angulo(uint64_t semilla_fila, uint32_t ip) {
    const auto h = mezclar(semilla_fila ^ ip);
    const double u = (double(h >> 12) + 0.5) * 0x1p-52;
    return pi * (u - 0.5);
}

inline double peso(uint64_t fila, uint32_t ip) {
    return std::tan(angulo(fila, ip));
}

double mediana(std::vector<double> valores) {
    const auto centro = valores.begin() + valores.size()/2;
    std::nth_element(valores.begin(), centro, valores.end());
    if (valores.size() % 2) return *centro;
    return (*centro + *std::max_element(valores.begin(), centro)) / 2;
}

double distancia_vectores(const std::vector<double>& a, const std::vector<double>& b) {
    std::vector<double> d(a.size());
    for (size_t j = 0; j < a.size(); ++j) d[j] = std::abs(a[j] - b[j]);
    return mediana(std::move(d));
}

struct Sketch {
    uint64_t semilla;
    std::vector<uint64_t> filas;
    std::vector<double> y;
    Sketch(size_t k, uint64_t s) : semilla(s), filas(k), y(k) {
        if (!k) throw std::invalid_argument("k debe ser positivo");
        for (size_t j = 0; j < k; ++j) filas[j] = mezclar(mezclar(s) ^ (j+1));
    }
    void actualizar(uint32_t ip, uint32_t cantidad) {
        size_t j = 0;
#ifdef MAWI_TAN_VECTORIAL
        const size_t fin = y.size() - y.size()%4;
        for (; j < fin; j += 4) sumar_cuatro(filas.data()+j, y.data()+j, ip, cantidad);
#endif
        for (; j < y.size(); ++j) y[j] += cantidad * peso(filas[j], ip);
    }
    double distancia(const Sketch& otro) const {
        if (semilla != otro.semilla || y.size() != otro.y.size())
            throw std::invalid_argument("Coincidencia de semilla y k requerida");
        return distancia_vectores(y, otro.y);
    }
};

struct Par { uint32_t ip = 0, cuenta = 0; };
static_assert(sizeof(Par) == 8);
class Cache {
    std::vector<Par> celdas;
    size_t mascara;
    bool potencia_dos;
    void descargar(Sketch& s, Par& c) {
        if (c.cuenta) { s.actualizar(c.ip, c.cuenta); ++llamadas; c.cuenta = 0; }
    }
public:
    uint64_t llamadas = 0;
    explicit Cache(size_t b) : celdas(b), mascara(b ? b-1 : 0),
                               potencia_dos(b && (b & (b-1)) == 0) {}
    void registrar(Sketch& s, uint32_t ip) {
        if (celdas.empty()) { s.actualizar(ip, 1); ++llamadas; return; }
        const uint64_t h = mezclar(ip);
        auto& c = celdas[potencia_dos ? (h & mascara) : h % celdas.size()];
        if (c.cuenta && (c.ip != ip || c.cuenta == UINT32_MAX)) descargar(s, c);
        c.ip = ip;
        ++c.cuenta;
    }
    void vaciar(Sketch& s) { for (auto& c : celdas) descargar(s,c); }
};

void validar(const std::string& ruta) {
    Sketch s(512,42), vacio(512,42);
    const uint32_t ip = 0xC0A80001;
    if (mezclar(0) != 0xE220A8397B1DCDAFULL) throw std::runtime_error("Mezclar(0)");
    auto f = salida(ruta);
    f << "prueba,valor\n";
    const double ref[] = {-0.889927650,-2.088573016,-26.926917514};
    for (int j = 0; j < 3; ++j) {
        const double v = peso(s.filas[j],ip);
        if (std::abs(v-ref[j]) > 1e-8) throw std::runtime_error("Peso de referencia");
        f << "peso" << j+1 << ',' << v << '\n';
    }
    std::vector<double> pesos;
    size_t distintos = 0;
    for (uint32_t i = 1; i <= 2048; ++i)
        for (size_t j = 0; j < s.y.size(); ++j) {
            const auto v = peso(s.filas[j],i);
            pesos.push_back(std::abs(v));
            distintos += v != peso(vacio.filas[j],i);
        }
    const double m = mediana(pesos);
    if (distintos || std::abs(m-1) > 0.02) throw std::runtime_error("Consistencia o distribución");
    s.actualizar(ip,10000);
    const double estimacion = s.distancia(vacio);
    if (std::abs(estimacion/10000-1) > 0.2) throw std::runtime_error("Validación de IP única");
    f << "n_pesos," << pesos.size() << "\nmediana_abs," << m << "\npesos_distintos," << distintos
      << "\ncuenta_unica,10000\nestimacion_unica," << estimacion << '\n';
}

int main(int argc, char** argv) try {
    if (argc==3 && std::string(argv[1])=="validar") { validar(argv[2]); return 0; }
    if (argc!=9) throw std::invalid_argument("cauchy archivo.bin T k semilla B limite_intervalos salida.csv medicion.csv (0 = sin límite)");
    const unsigned t=std::stoul(argv[2]), k=std::stoul(argv[3]), limite=std::stoul(argv[6]);
    const auto semilla=std::stoull(argv[4]), b=std::stoull(argv[5]);
    auto out=salida(argv[7]), met=salida(argv[8]);
    out << "q,cerrado,N";
    for (unsigned j=1;j<=k;++j) out << ",y" << j;
    out << ",L_anterior\n";
    Sketch s(k,semilla);
    std::vector<double> anterior(k);
    Cache cache(b);
    uint64_t n = 0;
    // El anterior comparte la semilla y las filas del actual. Se archivan copias para comparar días.
    const auto inicio = std::chrono::steady_clock::now();
    const auto r = recorrer(argv[1],t,limite,[&](const Paquete& p){
        cache.registrar(s,p.destino); ++n;
    },[&](uint64_t q, bool cerrado){
        cache.vaciar(s);
        out << q << ',' << cerrado << ',' << n;
        for (const auto y : s.y) out << ',' << y;
        out << ',';
        if (cerrado && q>=2) out << distancia_vectores(s.y,anterior);
        out << '\n';
        s.y.swap(anterior);
        std::fill(s.y.begin(),s.y.end(),0.); n = 0;
    });
    out.flush();
    const double segundos = std::chrono::duration<double>(std::chrono::steady_clock::now()-inicio).count();
    met << "T,k,semilla,B,paquetes,llamadas,segundos,pps,D_us,Q\n" << t << ',' << k << ',' << semilla << ',' << b << ','
        << r.paquetes << ',' << cache.llamadas << ',' << segundos << ',' << r.paquetes/segundos << ','
        << r.ultimo-r.primero << ',' << r.intervalo << '\n';
    std::cerr << argv[7] << ": " << r.paquetes << " paquetes en " << segundos << " s\n";
    return 0;
} catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
