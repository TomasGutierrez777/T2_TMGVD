#include "traza.hpp"
#include <filesystem>
#include <iostream>
#include <memory_resource>
#include <sstream>
#include <unordered_map>

namespace fs = std::filesystem;
using Tabla = std::unordered_map<uint32_t,uint64_t>;

// Cuenta nodos, cubetas y el máximo temporal de las dos tablas de la referencia.
class Memoria : public std::pmr::memory_resource {
    size_t actual = 0;
    void* do_allocate(size_t n, size_t a) override {
        auto p = std::pmr::new_delete_resource()->allocate(n,a);
        actual += n; pico = std::max(pico,actual);
        return p;
    }
    void do_deallocate(void* p, size_t n, size_t a) override {
        actual -= n; std::pmr::new_delete_resource()->deallocate(p,n,a);
    }
    bool do_is_equal(const std::pmr::memory_resource& otro) const noexcept override {
        return this == &otro;
    }
public:
    size_t pico = 0;
};

uint64_t dif(uint64_t a, uint64_t b) { return a > b ? a-b : b-a; }

template<class M, class Visitar>
uint64_t comparar(const M& a, const M& b, Visitar visitar) {
    uint64_t l = 0;
    for (const auto& [ip,n] : a) {
        const auto it = b.find(ip);
        const uint64_t m = it==b.end() ? 0 : it->second;
        l += dif(n,m); visitar(ip,n,m);
    }
    for (const auto& [ip,m] : b) if (!a.count(ip)) { l += m; visitar(ip,0,m); }
    return l;
}
template<class M> void guardar(const fs::path& ruta, const M& tabla) {
    auto f=salida(ruta,true);
    for (const auto& [ip,n] : tabla) {
        f.write(reinterpret_cast<const char*>(&ip),sizeof ip);
        f.write(reinterpret_cast<const char*>(&n),sizeof n);
    }
}
Tabla leer(const fs::path& ruta) {
    std::ifstream f(ruta,std::ios::binary);
    if (!f) throw std::runtime_error("Faltan cuentas en " + ruta.string());
    Tabla tabla;
    tabla.reserve(fs::file_size(ruta)/12);
    uint32_t ip; uint64_t n;
    while (f.read(reinterpret_cast<char*>(&ip),sizeof ip)) {
        if (!f.read(reinterpret_cast<char*>(&n),sizeof n)) throw std::runtime_error("Cuenta incompleta");
        tabla.emplace(ip,n);
    }
    return tabla;
}

void intervalos(const std::string& bin, unsigned t, const std::string& csv, const std::string& dir) {
    auto out=salida(csv);
    out << "q,cerrado,N,L,memoria_pico_bytes\n";
    Memoria memoria;
    std::pmr::unordered_map<uint32_t,uint64_t> anterior(&memoria),actual(&memoria);
    Tabla total;
    uint64_t n=0;
    const bool archivar=dir!="-";
    if (archivar) fs::create_directories(dir);
    auto r=recorrer(bin,t,0,[&](const Paquete& p){ ++actual[p.destino]; ++n; },
        [&](uint64_t q,bool cerrado){
            out << q << ',' << cerrado << ',' << n << ',';
            if (q>=2 && cerrado) out << comparar(anterior,actual,[](auto,auto,auto){});
            out << ',' << memoria.pico << '\n';
            if (archivar) {
                for (const auto& [ip,v]: actual) total[ip]+=v;
                if (cerrado) guardar(fs::path(dir)/std::to_string(q),actual);
            }
            actual.swap(anterior); actual.clear(); n=0;
        });
    if (archivar) {
        guardar(fs::path(dir)/"total",total);
        auto meta=salida((fs::path(dir)/"cerrados").string());
        meta << r.intervalo-1 << '\n';
    }
    auto meta=salida(csv+".meta");
    meta << "D_us,Q,paquetes,memoria_pico_bytes\n" << r.ultimo-r.primero << ',' << r.intervalo << ',' << r.paquetes << ',' << memoria.pico << '\n';
}

struct Aporte { uint32_t ip; uint64_t a,b; };
void entre(const fs::path& a, const fs::path& b, const std::string& csv, const std::string& top) {
    unsigned qa=0,qb=0;
    if (!(std::ifstream(a/"cerrados")>>qa) || !(std::ifstream(b/"cerrados")>>qb)) throw std::runtime_error("Faltan intervalos exactos");
    auto out=salida(csv), listado=salida(top);
    out << "intervalo,N_a,N_b,L\n";
    listado << "ip,a,b,cambio_abs\n";
    auto uno=[&](const std::string& nombre){
        const auto ta=leer(a/nombre),tb=leer(b/nombre);
        uint64_t na=0,nb=0;
        std::vector<Aporte> mayores;
        auto precede=[](const Aporte& x,const Aporte& y){
            if (dif(x.a,x.b)!=dif(y.a,y.b)) return dif(x.a,x.b)>dif(y.a,y.b);
            return x.ip<y.ip;
        };
        const bool completo=nombre=="total";
        const auto l=comparar(ta,tb,[&](uint32_t ip,uint64_t x,uint64_t y){
            na+=x; nb+=y;
            if (completo && (mayores.size()<5 || dif(x,y)>=dif(mayores.back().a,mayores.back().b))) {
                mayores.push_back({ip,x,y});
                std::sort(mayores.begin(),mayores.end(),precede);
                if (mayores.size()>5) mayores.pop_back();
            }
        });
        out << nombre << ',' << na << ',' << nb << ',' << l << '\n';
        for (const auto& v:mayores) listado << v.ip << ',' << v.a << ',' << v.b << ',' << dif(v.a,v.b) << '\n';
    };
    for (unsigned q=1;q<=std::min(qa,qb);++q) uno(std::to_string(q));
    uno("total");
}

struct Perfil {
    std::array<uint64_t,256> protocolos{};
    std::unordered_map<uint32_t,uint64_t> origen,destino;
};
void perfiles(const std::string& bin,const std::string& top,const std::string& csv) {
    std::ifstream lista(top);
    if (!lista) throw std::runtime_error("Falta el listado de IP");
    std::unordered_map<uint32_t,Perfil> objetivos;
    std::string linea;
    std::getline(lista,linea);
    while(std::getline(lista,linea)) objetivos[std::stoul(linea.substr(0,linea.find(',')))];
    std::array<uint64_t,256> global{};
    recorrer(bin,60,0,[&](const Paquete& p){
        ++global[p.protocolo];
        auto it=objetivos.find(p.destino);
        if (it==objetivos.end()) return;
        auto& v=it->second; ++v.protocolos[p.protocolo];
        if (p.protocolo==6 || p.protocolo==17) {
            const uint32_t base=uint32_t(p.protocolo)<<16;
            ++v.origen[base|p.puerto_origen]; ++v.destino[base|p.puerto_destino];
        }
    },[](uint64_t,bool){});
    auto out=salida(csv); out << "ip,tipo,proto,puerto,paquetes\n";
    for (size_t i=0;i<global.size();++i) if (global[i]) out << "*,protocolo," << i << ",," << global[i] << '\n';
    for (const auto& [ip,v]:objetivos) {
        for (size_t i=0;i<v.protocolos.size();++i) if (v.protocolos[i]) out << ip << ",protocolo," << i << ",," << v.protocolos[i] << '\n';
        for (const auto& [clave,n]:v.origen) out << ip << ",origen," << (clave>>16) << ',' << (clave&65535) << ',' << n << '\n';
        for (const auto& [clave,n]:v.destino) out << ip << ",destino," << (clave>>16) << ',' << (clave&65535) << ',' << n << '\n';
    }
}
int main(int argc, char** argv) try {
    if (argc==6 && std::string(argv[1])=="intervalos") intervalos(argv[2],std::stoul(argv[3]),argv[4],argv[5]);
    else if (argc==6 && std::string(argv[1])=="entre") entre(argv[2],argv[3],argv[4],argv[5]);
    else if (argc==5 && std::string(argv[1])=="perfil") perfiles(argv[2],argv[3],argv[4]);
    else throw std::invalid_argument("exacto intervalos BIN T CSV DIR_o_- | entre DIR_A DIR_B CSV TOP | perfil BIN TOP CSV");
    return 0;
} catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
