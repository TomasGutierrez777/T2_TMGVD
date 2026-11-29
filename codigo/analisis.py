"""Compara las salidas del sketch con las tablas exactas y construye la evidencia del informe."""
import argparse
from ipaddress import IPv4Address
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DIAS = (25, 26, 30)
TIEMPOS = (10, 30, 60, 120)
TAMANOS = (32, 128, 512)
SEMILLAS = (42, 43, 44, 45, 46)
B_PRINCIPAL = 65536


def vectores(tabla):
    return tabla.filter(regex=r"^y[0-9]+$").to_numpy(dtype=float)


def agrupar(tabla, segundos):
    grupos = (tabla["q"].to_numpy()-1) // (segundos//10)
    return tabla.groupby(grupos, sort=True).sum(numeric_only=True)


def estimar(a, b, k):
    return np.median(np.abs(a[..., :k] - b[..., :k]), axis=-1)


def guardar(tabla, raiz, nombre):
    tabla.to_csv(raiz / nombre, index=False, float_format="%.15g")
    return tabla


def duraciones(base, salida):
    filas = []
    for dia in DIAS:
        for t in TIEMPOS:
            ruta = base/f"exacto_{dia}_{t}.csv"
            exacto = pd.read_csv(ruta)
            meta = pd.read_csv(str(ruta)+".meta").iloc[0]
            duracion = int(meta.D_us)
            q = (duracion + t*1000000 - 1)//(t*1000000)
            emitidas = int(exacto.L.notna().sum())
            assert q == int(meta.Q) == len(exacto)
            assert emitidas == max(0,q-2)
            assert int(exacto.N.sum()) == int(meta.paquetes)
            assert exacto.cerrado.tolist() == [1]*(q-1)+[0]
            filas.append([dia,t,duracion/1e6,int(meta.paquetes),q,q-1,emitidas,int(meta.memoria_pico_bytes)])
    return guardar(pd.DataFrame(filas,columns=["dia","T","D_s","paquetes","Q","cerrados","comparaciones","mem_exacta_B"]),salida,"duraciones.csv")


def consecutivos(base, salida, dur):
    semillas = {s: pd.read_csv(base/f"d26_t10_s{s}.csv") for s in SEMILLAS}
    registros = []
    for t in TIEMPOS:
        exacto = pd.read_csv(base/f"exacto_26_{t}.csv")
        for semilla, traza in semillas.items():
            ventanas = agrupar(traza,t)
            np.testing.assert_array_equal(ventanas.N,exacto.N)
            y = vectores(ventanas)
            seleccion = exacto.L.notna().to_numpy()
            for k in TAMANOS:
                desde = np.where(seleccion)[0]
                est = estimar(y[desde],y[desde-1],k)
                if t==10 and k==512:
                    np.testing.assert_allclose(traza.loc[seleccion,"L_anterior"],est,rtol=1e-12)
                L = exacto.L.to_numpy()[desde]
                n = exacto.N.to_numpy()
                den = n[desde]+n[desde-1]
                for i,pos in enumerate(desde):
                    registros.append((t,k,semilla,pos+1,n[pos-1],n[pos],int(L[i]),est[i],L[i]/den[i] if den[i] else np.nan,est[i]/den[i] if den[i] else np.nan))
    detalle = pd.DataFrame(registros,columns=["T","k","semilla","q","N_anterior","N","L","L_est","r","r_est"])
    detalle["cociente"] = detalle.L_est/detalle.L.replace(0,np.nan)
    detalle["error"] = (detalle.cociente-1).abs()
    guardar(detalle,salida,"intervalos.csv")
    resumen=[]
    for (t,k), g in detalle.groupby(["T","k"]):
        memoria_exacta = dur.query("dia == 26 and T == @t").mem_exacta_B.iloc[0]
        resumen.append([t,k,len(g),g.error.mean(),g.error.quantile(.95),g.cociente.std(ddof=1),
                        np.pi/(2*np.sqrt(k)),(8*B_PRINCIPAL+16*k)/1024,(8*B_PRINCIPAL+32*k)/1024,
                        memoria_exacta/2**20])
    tabla = pd.DataFrame(resumen,columns=["T","k","pares_semillas","error_medio","p95","desv","teoria","mem_base_KiB","mem_pico_KiB","mem_exacta_MiB"])
    guardar(tabla,salida,"resumen.csv")
    return detalle, semillas


def validaciones(base, salida, semillas):
    val = pd.read_csv(salida/"validacion.csv").set_index("prueba").valor.to_dict()
    def par(b):
        datos = pd.read_csv(base/f"val_cache_{b}.csv")
        y = vectores(datos)
        assert len(datos)==2 and datos.cerrado.eq(1).all()
        return float(estimar(y[0],y[1],512))
    a,b = par(0),par(4096)
    val.update(sin_cache=a,con_cache=b,diferencia_rel=abs(b-a)/a)
    assert val["diferencia_rel"] < 1e-8
    primero = vectores(semillas[42])[0]
    otro = vectores(semillas[43])[0]
    val["control_mismo_minuto_mixto"] = float(estimar(vectores(agrupar(semillas[42],60))[0],vectores(agrupar(semillas[43],60))[0],512))
    assert estimar(primero,primero,512) == 0 and not np.array_equal(primero,otro)
    guardar(pd.DataFrame(val.items(),columns=["prueba","valor"]),salida,"validaciones.csv")
    return val


def entre_dias(base,salida,semillas):
    s = {25:pd.read_csv(base/"d25_t60_s42.csv"),26:agrupar(semillas[42],60),30:pd.read_csv(base/"d30_t60_s42.csv")}
    alterna = vectores(agrupar(semillas[43],60))
    filas = []
    for a,b in ((25,26),(26,30)):
        ref = pd.read_csv(base/f"entre_{a}_{b}.csv",dtype={"intervalo":str})
        va,vb = vectores(s[a]),vectores(s[b])
        for fila in ref.itertuples(index=False):
            if fila.intervalo=="total":
                x,z = va.sum(axis=0),vb.sum(axis=0)
                otro = alterna.sum(axis=0)
                na,nb=s[a].N.sum(),s[b].N.sum()
            else:
                idx = int(fila.intervalo)-1
                x,z,otro = va[idx],vb[idx],alterna[idx]
                na,nb = s[a].N.iloc[idx],s[b].N.iloc[idx]
            assert (na,nb)==(fila.N_a,fila.N_b)
            est = estimar(x,z,512)
            # Control de semillas incompatibles solicitado en el enunciado.
            mezcla = estimar(x,otro,512) if b==26 else estimar(otro,z,512)
            den = na+nb
            assert abs(na-nb) <= fila.L <= den
            filas.append([a,b,fila.intervalo,na,nb,fila.L,est,mezcla,fila.L/den,est/den,
                          abs(est/fila.L-1),abs(mezcla/fila.L-1),abs(na-nb)])
    return guardar(pd.DataFrame(filas,columns=["dia_a","dia_b","intervalo","N_a","N_b","L","L_est","L_mixta","r","r_est","error","error_mixto","dif_totales"]),salida,"entre_dias.csv")


def rendimiento(base,salida,semillas):
    datos=[]
    for b in (0,256,4096,65536):
        fila=pd.read_csv(base/f"bench_{b}_med.csv").iloc[0]
        assert int(fila.B)==b
        directo=pd.read_csv(base/f"bench_{b}.csv")
        if b:
            agregado=agrupar(semillas[42],60)
            np.testing.assert_array_equal(directo.N,agregado.N)
            y=vectores(agregado)
            np.testing.assert_allclose(directo.L_anterior.dropna(),estimar(y[1:-1],y[:-2],512),rtol=1e-8)
        else:
            assert fila.paquetes==fila.llamadas and len(directo)==1
        datos.append([b,"primer intervalo" if b==0 else "traza completa",int(fila.paquetes),int(fila.llamadas),
                      fila.llamadas/fila.paquetes,fila.segundos,fila.pps])
    return guardar(pd.DataFrame(datos,columns=["B","alcance","paquetes","llamadas","phi","segundos","pps"]),salida,"rendimiento.csv")


def perfiles(base,salida):
    top=pd.read_csv(base/"top_26_30.csv")
    top["direccion"]=top.ip.map(lambda i:str(IPv4Address(int(i))))
    guardar(top,salida,"mayores_cambios.csv")
    filas,globales=[],[]
    for dia in DIAS:
        p=pd.read_csv(base/f"perfil_{dia}.csv",dtype={"ip":str})
        globales_dia = p[(p.ip=="*") & (p.tipo=="protocolo")].copy()
        total=globales_dia.paquetes.sum()
        for it in globales_dia.itertuples():
            globales.append([dia,it.proto,int(it.paquetes),it.paquetes/total])
        for ip,direccion in zip(top.ip,top.direccion):
            d=p[p.ip==str(ip)]
            prot=d[d.tipo=="protocolo"].sort_values(["paquetes","proto"],ascending=[False,True])
            total_ip=int(prot.paquetes.sum())
            proto=int(prot.iloc[0].proto) if len(prot) else -1
            reg=[dia,int(ip),direccion,total_ip,proto,int(prot.iloc[0].paquetes) if len(prot) else 0]
            for tipo in ("origen","destino"):
                ports=d[(d.tipo==tipo)&(d.proto==proto)].sort_values(["paquetes","puerto"],ascending=[False,True])
                reg.extend((int(ports.iloc[0].puerto),int(ports.iloc[0].paquetes)) if len(ports) else (-1,0))
            filas.append(reg)
    t=pd.DataFrame(filas,columns=["dia","ip","direccion","paquetes","proto","n_proto","sport","n_sport","dport","n_dport"])
    for j,dia in (("a",26),("b",30)):
        np.testing.assert_array_equal(t[t.dia==dia].paquetes,top[j])
    guardar(t,salida,"perfiles_ip.csv")
    guardar(pd.DataFrame(globales,columns=["dia","proto","paquetes","fraccion"]),salida,"protocolos.csv")


def figura(detalle,salida):
    with plt.rc_context({"font.family":"DejaVu Sans","font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42}):
        fig,axes=plt.subplots(2,2,figsize=(8.2,3.7),sharey=True,layout="constrained")
        for ax,t in zip(axes.flat,TIEMPOS):
            d=detalle.query("T == @t and k == 512 and semilla == 42")
            x=d.q*t/60
            ax.plot(x,d.r,color="#20252d",lw=1.5,label="Exacto")
            ax.plot(x,d.r_est,color="#187b85",lw=1.15,ls="--",marker=".",ms=2.8,label="Sketch")
            ax.set_title(f"Intervalos de {t} s",loc="left",fontsize=10)
            ax.set_xlim(0,15)
            ax.set_xticks([0,3,6,9,12,15])
            ax.grid(axis="y",alpha=.18)
        axes[0,0].legend(loc="upper left",frameon=False,ncol=2,fontsize=8)
        fig.supxlabel("Minutos transcurridos desde el primer paquete",fontsize=10)
        fig.supylabel("Cambio relativo r",fontsize=10)
        fig.savefig(salida/"intervalos.pdf",bbox_inches="tight")
        plt.close(fig)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("resultados",type=Path)
    args=ap.parse_args()
    salida=args.resultados
    base=salida/"base"
    dur = duraciones(base,salida)
    detalle, semillas = consecutivos(base,salida,dur)
    validaciones(base,salida,semillas)
    entre_dias(base,salida,semillas)
    rendimiento(base,salida,semillas)
    perfiles(base,salida)
    figura(detalle,salida)


if __name__=="__main__":
    main()
